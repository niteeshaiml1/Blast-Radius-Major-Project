"""Reading source files safely: from a folder, a zip archive or a git revision. Nothing is ever executed."""
from __future__ import annotations

import io
import os
import re
import subprocess
import zipfile
from functools import lru_cache

SOURCE_EXT = {".py": "python", ".js": "javascript", ".jsx": "javascript", ".mjs": "javascript", ".cjs": "javascript",
              ".ts": "typescript", ".tsx": "tsx", ".mts": "typescript", ".cts": "typescript",
              ".java": "java", ".go": "go"}
# Non-source files that still matter for resolution (tsconfig paths, Go module name).
SUPPORT_FILES = {"tsconfig.json", "jsconfig.json", "go.mod", "package.json"}
ALWAYS_SKIP = {".git", "node_modules", ".venv", "venv", "env", "__pycache__", ".mypy_cache", ".pytest_cache", ".tox",
               "site-packages", ".idea", ".vscode", "dist", "build", "out", "target", ".next", ".nuxt", "coverage",
               "vendor", "bower_components", ".gradle", ".terraform", ".cache", "htmlcov", ".blast"}
DANGEROUS_ROOTS = {"/", "/home", "/users", "/usr", "/etc", "/var", "/bin", "/system", "/library", "/applications"}


class SourceError(Exception):
    """A problem the user can fix (wrong folder, too big, bad zip)."""


def language_of(path: str) -> str | None:
    return SOURCE_EXT.get(os.path.splitext(path)[1].lower())


@lru_cache(maxsize=512)
def _glob_re(pattern: str) -> re.Pattern:
    """gitignore-like glob -> regex. `**` crosses folders, `*` does not. A pattern without '/'
    matches the file or folder name anywhere in the tree."""
    p = pattern.strip()
    anchored = p.startswith("/")
    p = p.strip("/")
    out, i = "", 0
    while i < len(p):
        c = p[i]
        if p.startswith("**/", i):
            out += "(?:.*/)?"
            i += 3
        elif p.startswith("**", i):
            out += ".*"
            i += 2
        elif c == "*":
            out += "[^/]*"
            i += 1
        elif c == "?":
            out += "[^/]"
            i += 1
        else:
            out += re.escape(c)
            i += 1
    if "/" not in pattern.strip("/") and not anchored:
        return re.compile(r"(?:^|.*/)" + out + r"(?:/.*)?$")
    return re.compile("^" + out + r"(?:/.*)?$")


def match_glob(path: str, pattern: str) -> bool:
    return bool(_glob_re(pattern).match(path))


def match_any(path: str, patterns) -> bool:
    return any(match_glob(path, p) for p in patterns)


def read_ignore_files(root: str) -> list[str]:
    pats = []
    for name in (".gitignore", ".blastignore"):
        fp = os.path.join(root, name)
        if os.path.isfile(fp):
            try:
                with open(fp, encoding="utf-8", errors="replace") as fh:
                    for line in fh:
                        line = line.strip()
                        if line and not line.startswith(("#", "!")):
                            pats.append(line)
            except OSError:
                pass
    return pats


def check_root(path: str) -> str:
    root = os.path.realpath(os.path.expanduser(path))
    if not os.path.isdir(root):
        raise SourceError(f"Folder not found: {path}")
    low = root.replace("\\", "/").rstrip("/").lower() or "/"
    home = os.path.realpath(os.path.expanduser("~")).replace("\\", "/").rstrip("/").lower()
    if low in DANGEROUS_ROOTS or low == home or re.fullmatch(r"[a-z]:", low) or low in (home + "/downloads", home + "/desktop", home + "/documents"):
        raise SourceError("That looks like a system, home or Downloads folder. Choose the folder of ONE project "
                          "(the one you open in VS Code).")
    return root


def safe_rel(p: str) -> str:
    """Normalise a relative path and refuse anything that escapes the project."""
    p = p.replace("\\", "/").lstrip("/")
    parts = [x for x in p.split("/") if x not in ("", ".")]
    if not parts or any(x == ".." for x in parts) or re.match(r"^[A-Za-z]:", parts[0]):
        raise SourceError(f"Unsafe path: {p!r}")
    return "/".join(parts)


def is_ignored(rel: str, patterns) -> bool:
    parts = rel.split("/")
    if any(x in ALWAYS_SKIP or (x.startswith(".") and x not in (".", "..")) for x in parts[:-1]):
        return True
    return match_any(rel, patterns) if patterns else False


def walk_folder(root: str, extra_ignore=(), limits=None):
    """Yield relative paths of source and support files under `root`, honouring ignore rules and limits."""
    limits = limits or {}
    max_files = int(limits.get("max_files", 5000))
    max_bytes = int(limits.get("max_file_bytes", 1_500_000))
    patterns = list(extra_ignore) + read_ignore_files(root)
    n = scanned = 0
    for dp, dirs, files in os.walk(root):
        if "pyvenv.cfg" in files:  # a virtual environment, whatever its name
            dirs[:] = []
            continue
        rel_dir = os.path.relpath(dp, root).replace(os.sep, "/")
        rel_dir = "" if rel_dir == "." else rel_dir + "/"
        dirs[:] = sorted(d for d in dirs if d not in ALWAYS_SKIP and not d.startswith(".")
                         and not (patterns and match_any(rel_dir + d, patterns)))
        scanned += len(files)
        if scanned > 400_000:
            raise SourceError("This folder holds a huge number of files; it looks like a parent folder. Choose one project.")
        for f in sorted(files):
            rel = rel_dir + f
            if language_of(f) is None and f not in SUPPORT_FILES:
                continue
            if patterns and match_any(rel, patterns):
                continue
            try:
                if os.path.getsize(os.path.join(dp, f)) > max_bytes:
                    continue
            except OSError:
                continue
            if language_of(f):
                n += 1
                if n > max_files:
                    raise SourceError(f"More than {max_files:,} source files. Choose a single project folder, "
                                      "or raise limits.max_files in blast.yml.")
            yield rel


def read_text(path: str) -> str | None:
    try:
        with open(path, "rb") as fh:
            data = fh.read()
    except OSError:
        return None
    if b"\x00" in data[:4096]:
        return None  # binary
    return data.decode("utf-8", errors="replace")


def load_folder(root: str, cfg: dict) -> dict[str, str]:
    root = check_root(root)
    out: dict[str, str] = {}
    total = 0
    cap = int(cfg.get("limits", {}).get("max_total_bytes", 80_000_000))
    for rel in walk_folder(root, cfg.get("ignore", []), cfg.get("limits")):
        text = read_text(os.path.join(root, rel))
        if text is None:
            continue
        total += len(text)
        if total > cap:
            raise SourceError("The project is larger than the configured size limit (limits.max_total_bytes).")
        out[rel] = text
    return out


def load_zip(data: bytes, cfg: dict) -> dict[str, str]:
    """Read sources from a zip in memory (zip-bomb and path-traversal safe). A single top folder is stripped."""
    limits = cfg.get("limits", {})
    max_total = int(limits.get("max_total_bytes", 80_000_000))
    max_file = int(limits.get("max_file_bytes", 1_500_000))
    try:
        zf = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as e:
        raise SourceError("That file is not a valid zip archive.") from e
    infos = [i for i in zf.infolist() if not i.is_dir()]
    if sum(i.file_size for i in infos) > max_total * 3:
        raise SourceError("The archive expands to more than the allowed size.")
    names = [i.filename.replace("\\", "/") for i in infos]
    tops = {n.split("/")[0] for n in names}
    strip = len(tops) == 1 and all("/" in n for n in names)
    patterns = list(cfg.get("ignore", []))
    out, total = {}, 0
    for info, name in zip(infos, names):
        if strip:
            name = name.split("/", 1)[1]
        try:
            rel = safe_rel(name)
        except SourceError:
            continue
        base = rel.rsplit("/", 1)[-1]
        if (language_of(base) is None and base not in SUPPORT_FILES) or info.file_size > max_file or is_ignored(rel, patterns):
            continue
        raw = zf.read(info)
        if b"\x00" in raw[:4096]:
            continue
        total += len(raw)
        if total > max_total:
            raise SourceError("The archive is larger than the allowed size.")
        out[rel] = raw.decode("utf-8", errors="replace")
    if not any(language_of(p) for p in out):
        raise SourceError("No supported source files (Python, JavaScript, TypeScript, Java, Go) were found in the archive.")
    return out


def download_github(url: str, cfg: dict, timeout: int = 60) -> tuple[str, dict[str, str]]:
    """Download a PUBLIC GitHub repository as a zip (no account needed) and read it."""
    import urllib.request
    m = re.match(r"^https?://github\.com/([\w.-]+)/([\w.-]+?)(?:\.git)?(?:/tree/([\w./-]+))?/?$", url.strip())
    if not m:
        raise SourceError("Use a link like https://github.com/owner/repo")
    owner, repo, ref = m.group(1), m.group(2), m.group(3) or "HEAD"
    zurl = f"https://codeload.github.com/{owner}/{repo}/zip/{ref}" if ref != "HEAD" else f"https://api.github.com/repos/{owner}/{repo}/zipball"
    req = urllib.request.Request(zurl, headers={"User-Agent": "blast-radius"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = r.read(int(cfg.get("limits", {}).get("max_total_bytes", 80_000_000)) + 1)
    except Exception as e:
        raise SourceError(f"Could not download {owner}/{repo}: {e}. Only public repositories work without signing in.") from e
    return f"{owner}/{repo}", load_zip(data, cfg)


# ----------------------------------------------------------------------------------------------- git
class GitError(SourceError):
    pass


def git(root: str, *args: str, check: bool = True, timeout: int = 60) -> str:
    try:
        r = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, timeout=timeout,
                           encoding="utf-8", errors="replace")
    except FileNotFoundError as e:
        raise GitError("git is not installed or not on PATH.") from e
    except subprocess.TimeoutExpired as e:
        raise GitError("git took too long.") from e
    if check and r.returncode != 0:
        raise GitError((r.stderr or r.stdout).strip()[:400] or f"git {' '.join(args)} failed")
    return r.stdout


def is_git_repo(root: str) -> bool:
    try:
        return git(root, "rev-parse", "--is-inside-work-tree", check=False).strip() == "true"
    except GitError:
        return False


def git_toplevel(root: str) -> str:
    return git(root, "rev-parse", "--show-toplevel").strip()


def default_base(root: str) -> str:
    """Best guess of the branch a change will be merged into."""
    for ref in ("origin/main", "origin/master", "main", "master"):
        if git(root, "rev-parse", "--verify", "--quiet", ref, check=False).strip():
            head = git(root, "rev-parse", "HEAD", check=False).strip()
            base = git(root, "merge-base", ref, "HEAD", check=False).strip()
            if base and base != head:
                return base
            return ref
    return "HEAD"


def load_git_revision(root: str, ref: str, cfg: dict) -> dict[str, str]:
    """All supported files as they were at `ref` (read with git, nothing is checked out)."""
    top = git_toplevel(root)
    prefix = os.path.relpath(os.path.realpath(root), os.path.realpath(top)).replace(os.sep, "/")
    prefix = "" if prefix == "." else prefix + "/"
    listing = git(top, "ls-tree", "-r", "-z", "--name-only", ref, "--", prefix or ".")
    patterns = list(cfg.get("ignore", [])) + read_ignore_files(root)
    out = {}
    for full in listing.split("\0"):
        if not full or not full.startswith(prefix):
            continue
        rel = full[len(prefix):]
        base = rel.rsplit("/", 1)[-1]
        if (language_of(base) is None and base not in SUPPORT_FILES) or is_ignored(rel, patterns):
            continue
        try:
            out[rel] = git(top, "show", f"{ref}:{full}")
        except GitError:
            continue
    return out


def changed_files_vs(root: str, base: str) -> list[dict]:
    """Files that differ between `base` and the working tree (committed + uncommitted + untracked)."""
    out, seen = [], set()
    raw = git(root, "diff", "--name-status", "-M", "--relative", base, "--")
    for line in raw.splitlines():
        parts = line.split("\t")
        st = parts[0][:1]
        if st == "R" and len(parts) >= 3:
            out.append({"path": parts[2], "status": "R", "old_path": parts[1]})
            seen.add(parts[2])
        elif len(parts) >= 2:
            out.append({"path": parts[1], "status": st})
            seen.add(parts[1])
    for p in git(root, "ls-files", "--others", "--exclude-standard").splitlines():
        if p and p not in seen:
            out.append({"path": p, "status": "A"})
    return out


def diff_hunks(root: str, base: str, path: str) -> list[tuple[int, int]]:
    """Line ranges (in the NEW file) that changed, from `git diff -U0`."""
    raw = git(root, "diff", "-U0", "--relative", base, "--", path, check=False)
    hunks = []
    for m in re.finditer(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@", raw, re.M):
        start, count = int(m.group(1)), int(m.group(2) or 1)
        hunks.append((start, start + max(count, 1) - 1))
    return hunks


def churn(root: str, days: int = 90) -> dict[str, dict]:
    """How often each file changed recently and how many of those commits look like bug fixes."""
    try:
        raw = git(root, "log", f"--since={days}.days", "--name-only", "--relative", "--format=@@%s", check=False, timeout=30)
    except GitError:
        return {}
    stats: dict[str, dict] = {}
    is_fix = False
    for line in raw.splitlines():
        if line.startswith("@@"):
            is_fix = bool(re.search(r"\b(fix|bug|hotfix|revert|patch|crash|broken)\b", line[2:], re.I))
        elif line.strip():
            s = stats.setdefault(line.strip(), {"commits": 0, "fixes": 0})
            s["commits"] += 1
            s["fixes"] += int(is_fix)
    return stats
