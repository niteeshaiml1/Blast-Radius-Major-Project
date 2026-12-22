"""Fact extraction for JavaScript, TypeScript, Java and Go.

Uses tree-sitter (real syntax trees) when `tree-sitter-language-pack` is installed, and falls back to
regular expressions otherwise. Either way the output is the same small "facts" record per file:
imports, top-level symbols with line spans, calls made by each symbol, and type references.
Nothing is executed.
"""
from __future__ import annotations

import hashlib
import re

try:
    from tree_sitter_language_pack import get_parser as _ts_get_parser
except Exception:  # pragma: no cover - optional dependency
    _ts_get_parser = None

_PARSERS: dict[str, object] = {}
_FACT_CACHE: dict[str, dict] = {}


def tree_sitter_available() -> bool:
    return _ts_get_parser is not None


def _parser(lang: str):
    if lang not in _PARSERS:
        _PARSERS[lang] = _ts_get_parser(lang) if _ts_get_parser else None
    return _PARSERS[lang]


def extract(path: str, text: str, lang: str) -> dict:
    """Facts for one file, cached by content so an unchanged file is never parsed twice."""
    key = hashlib.sha1(f"{lang}\0{path}\0{text}".encode("utf-8", "replace")).hexdigest()
    hit = _FACT_CACHE.get(key)
    if hit is not None:
        return hit
    try:
        facts = _extract_ts(path, text, lang) if _parser(lang) is not None else _extract_regex(path, text, lang)
    except RecursionError:
        facts = _empty(text, lang)
        facts["error"] = "File too deeply nested to analyze"
    if len(_FACT_CACHE) > 20000:
        _FACT_CACHE.clear()
    _FACT_CACHE[key] = facts
    return facts


def _empty(text: str, lang: str) -> dict:
    return {"lang": lang, "lines": text.count("\n") + 1 if text else 0, "error": None, "imports": [], "symbols": [],
            "calls": [], "type_refs": [], "bases": {}, "package": None, "default_export": None, "module_stmts": [],
            "engine": "tree-sitter" if _parser(lang) is not None else "regex"}


# ================================================================================ tree-sitter extraction
def _txt(node) -> str:
    return node.text.decode("utf-8", "replace") if node is not None else ""


def _line(node) -> int:
    return node.start_point[0] + 1


def _end(node) -> int:
    return node.end_point[0] + 1


def _child(node, *types):
    for c in node.children:
        if c.type in types:
            return c
    return None


def _string_value(node) -> str:
    t = _txt(node)
    return t[1:-1] if len(t) >= 2 and t[0] in "'\"`" else t


def _dotted(node) -> str | None:
    """`a.b.c`, `this.x`, `pkg.Func` -> dotted text; anything more complex -> None."""
    if node is None:
        return None
    t = node.type
    if t in ("identifier", "property_identifier", "type_identifier", "field_identifier", "this", "super",
             "shorthand_property_identifier", "package_identifier"):
        return _txt(node)
    if t in ("member_expression", "field_access", "selector_expression", "scoped_identifier", "scoped_type_identifier",
             "qualified_type", "nested_identifier"):
        kids = [c for c in node.children if c.type not in (".", "?.", "::")]
        if len(kids) >= 2:
            left, right = _dotted(kids[0]), _dotted(kids[-1])
            if left and right:
                return f"{left}.{right}"
    if t in ("parenthesized_expression", "non_null_expression", "await_expression"):
        kids = [c for c in node.children if c.is_named]
        return _dotted(kids[0]) if kids else None
    if t == "generic_type":
        kids = [c for c in node.children if c.is_named]
        return _dotted(kids[0]) if kids else None
    return None


def _extract_ts(path: str, text: str, lang: str) -> dict:
    facts = _empty(text, lang)
    tree = _parser(lang).parse(text.encode("utf-8", "replace"))
    root = tree.root_node
    if root.has_error:
        bad = _first_error(root)
        facts["error"] = f"Syntax error near line {bad}" if bad else "Syntax error"
    if lang in ("javascript", "typescript", "tsx"):
        _js(root, facts)
    elif lang == "java":
        _java(root, facts)
    elif lang == "go":
        _go(root, facts)
    return facts


def _first_error(node):
    stack = [node]
    while stack:
        n = stack.pop()
        if n.type == "ERROR" or n.is_missing:
            return _line(n)
        if n.has_error:
            stack.extend(reversed(n.children))
    return None


def _walk(node, visit, owner, cls):
    """Depth-first walk that keeps track of the enclosing top-level symbol (`owner`) and class."""
    stack = [(node, owner, cls)]
    while stack:
        n, o, c = stack.pop()
        res = visit(n, o, c)
        if res is False:
            continue
        if isinstance(res, tuple):
            o, c = res
        for ch in reversed(n.children):
            stack.append((ch, o, c))


# ------------------------------------------------------------------------------------------- JS / TS
_JS_FUNC_VALUES = {"arrow_function", "function_expression", "function", "generator_function"}
_JS_BENIGN = {"import_statement", "comment", "empty_statement"}


def _js(root, f):
    syms = f["symbols"]

    def add_sym(name, kind, node, cls=None, exported=False):
        q = f"{cls}.{name}" if cls else name
        syms.append({"name": name, "qualname": q, "kind": kind, "start": _line(node), "end": _end(node), "class": cls,
                     "exported": exported})
        return q

    # ---- top level: imports, declarations, module statements
    for st in root.children:
        exported = st.type == "export_statement"
        decl = st
        if exported:
            src = _child(st, "string")
            if src is not None:  # export ... from './x'
                names = []
                clause = _child(st, "export_clause")
                if clause:
                    for sp in clause.children:
                        if sp.type == "export_specifier":
                            ids = [c for c in sp.children if c.is_named]
                            if ids:
                                names.append([_txt(ids[0]), _txt(ids[-1])])
                f["imports"].append({"kind": "js", "spec": _string_value(src), "line": _line(st), "names": names,
                                     "namespace": None, "default": None, "reexport": True})
                continue
            inner = [c for c in st.children if c.is_named and c.type not in ("comment", "decorator")]
            decl = inner[0] if inner else st
            if any(c.type == "default" for c in st.children):
                nm = decl.child_by_field_name("name") if decl is not st else None
                f["default_export"] = _txt(nm) if nm is not None else (_txt(decl) if decl.type == "identifier" else "default")
        t = decl.type
        if t == "import_statement":
            _js_import(decl, f)
        elif t in ("function_declaration", "generator_function_declaration", "function_signature"):
            nm = decl.child_by_field_name("name")
            if nm is not None:
                add_sym(_txt(nm), "function", st, exported=exported)
        elif t in ("class_declaration", "abstract_class_declaration", "class"):
            nm = decl.child_by_field_name("name")
            if nm is None:
                continue
            cname = _txt(nm)
            add_sym(cname, "class", st, exported=exported)
            her = _child(decl, "class_heritage")
            if her is not None:
                bases = []
                for c in her.children:
                    for b in (c.children if c.type in ("extends_clause", "implements_clause") else [c]):
                        d = _dotted(b)
                        if d and b.is_named:
                            bases.append(d)
                f["bases"][cname] = bases
            body = decl.child_by_field_name("body")
            for m in (body.children if body is not None else []):
                if m.type in ("method_definition", "method_signature", "abstract_method_signature"):
                    mn = m.child_by_field_name("name")
                    if mn is not None:
                        add_sym(_txt(mn), "method", m, cls=cname)
                elif m.type in ("public_field_definition", "field_definition"):
                    val = m.child_by_field_name("value")
                    mn = m.child_by_field_name("name") or m.child_by_field_name("property")
                    if val is not None and val.type in _JS_FUNC_VALUES and mn is not None:
                        add_sym(_txt(mn), "method", m, cls=cname)
        elif t in ("interface_declaration", "type_alias_declaration", "enum_declaration"):
            nm = decl.child_by_field_name("name")
            if nm is not None:
                add_sym(_txt(nm), "class" if t != "type_alias_declaration" else "type", st, exported=exported)
        elif t in ("lexical_declaration", "variable_declaration"):
            made = False
            for vd in decl.children:
                if vd.type != "variable_declarator":
                    continue
                nm, val = vd.child_by_field_name("name"), vd.child_by_field_name("value")
                if nm is None or nm.type != "identifier":
                    continue
                if val is not None and val.type in _JS_FUNC_VALUES:
                    add_sym(_txt(nm), "function", st, exported=exported)
                    made = True
                elif val is not None and val.type == "call_expression" and _dotted(val.child_by_field_name("function")) == "require":
                    _js_require(vd, nm, val, f)
                elif val is not None and val.type == "class":
                    add_sym(_txt(nm), "class", st, exported=exported)
                    made = True
                elif exported or (val is not None and val.type in ("object", "array", "call_expression", "new_expression")):
                    add_sym(_txt(nm), "variable", st, exported=exported)
                    made = True
            if not made:
                f["module_stmts"].append({"start": _line(st), "end": _end(st), "benign": False})
        elif t not in _JS_BENIGN:
            f["module_stmts"].append({"start": _line(st), "end": _end(st), "benign": t == "comment"})

    # ---- calls, owned by the symbol whose line span contains them
    spans = sorted((s for s in syms if s["kind"] in ("function", "method", "class", "variable")),
                   key=lambda s: (s["end"] - s["start"], s["kind"] != "method"))

    def owner_at(line):
        for s in spans:  # smallest enclosing span wins (method before its class)
            if s["start"] <= line <= s["end"]:
                return s["qualname"], s["class"] or (s["name"] if s["kind"] == "class" else None)
        return "<module>", None

    def visit(n, o, c):
        if n.type in ("call_expression", "new_expression"):
            fn = n.child_by_field_name("function") or n.child_by_field_name("constructor")
            d = _dotted(fn)
            if d and d not in ("require", "import"):
                ow, cl = owner_at(_line(n))
                f["calls"].append({"owner": ow, "callee": d, "line": _line(n), "new": n.type == "new_expression", "class": cl})
            if fn is not None and fn.type == "import":  # dynamic import('./x')
                args = n.child_by_field_name("arguments")
                s = _child(args, "string") if args is not None else None
                if s is not None:
                    f["imports"].append({"kind": "js", "spec": _string_value(s), "line": _line(n), "names": [],
                                         "namespace": None, "default": None, "dynamic": True})
        elif n.type in ("type_identifier",) and n.parent is not None and n.parent.type not in (
                "class_declaration", "interface_declaration", "type_alias_declaration", "abstract_class_declaration"):
            ow, _ = owner_at(_line(n))
            f["type_refs"].append({"owner": ow, "name": _txt(n), "line": _line(n)})
        elif n.type == "jsx_opening_element" or n.type == "jsx_self_closing_element":
            nm = n.child_by_field_name("name")
            d = _dotted(nm)
            if d and d[:1].isupper():
                ow, cl = owner_at(_line(n))
                f["calls"].append({"owner": ow, "callee": d, "line": _line(n), "new": False, "class": cl, "jsx": True})
        return None

    _walk(root, visit, "<module>", None)


def _js_import(node, f):
    src = _child(node, "string")
    if src is None:
        return
    imp = {"kind": "js", "spec": _string_value(src), "line": _line(node), "names": [], "namespace": None, "default": None}
    clause = _child(node, "import_clause")
    for c in (clause.children if clause is not None else []):
        if c.type == "identifier":
            imp["default"] = _txt(c)
        elif c.type == "namespace_import":
            ids = [x for x in c.children if x.type == "identifier"]
            if ids:
                imp["namespace"] = _txt(ids[-1])
        elif c.type == "named_imports":
            for sp in c.children:
                if sp.type == "import_specifier":
                    ids = [x for x in sp.children if x.type in ("identifier", "property_identifier", "string")]
                    if ids:
                        imp["names"].append([_txt(ids[0]), _txt(ids[-1])])
    f["imports"].append(imp)


def _js_require(vd, nm, call, f):
    args = call.child_by_field_name("arguments")
    s = _child(args, "string") if args is not None else None
    if s is None:
        return
    imp = {"kind": "js", "spec": _string_value(s), "line": _line(vd), "names": [], "namespace": None, "default": None}
    if nm.type == "identifier":
        imp["namespace"] = _txt(nm)
    f["imports"].append(imp)


# ------------------------------------------------------------------------------------------------ Java
_JAVA_TYPES = ("class_declaration", "interface_declaration", "enum_declaration", "record_declaration",
               "annotation_type_declaration")


def _java(root, f):
    syms = f["symbols"]
    for st in root.children:
        if st.type == "package_declaration":
            d = next((_dotted(c) for c in st.children if c.is_named and _dotted(c)), None)
            f["package"] = d
        elif st.type == "import_declaration":
            body = _txt(st).strip().rstrip(";")
            static = " static " in f" {body} "
            m = re.match(r"import\s+(?:static\s+)?([\w.]+?)(\.\*)?$", body)
            if m:
                f["imports"].append({"kind": "java", "spec": m.group(1), "wildcard": bool(m.group(2)), "static": static,
                                     "line": _line(st), "names": [], "namespace": None, "default": None})

    def types(node, outer):
        for st in node.children:
            if st.type not in _JAVA_TYPES:
                continue
            nm = st.child_by_field_name("name")
            if nm is None:
                continue
            cname = f"{outer}.{_txt(nm)}" if outer else _txt(nm)
            syms.append({"name": _txt(nm), "qualname": cname, "kind": "class", "start": _line(st), "end": _end(st),
                         "class": outer, "exported": True})
            bases = []
            for fld in ("superclass", "interfaces"):
                sub = st.child_by_field_name(fld)
                if sub is not None:
                    stack = [sub]
                    while stack:
                        x = stack.pop()
                        if x.type in ("type_identifier", "scoped_type_identifier"):
                            bases.append(_txt(x))
                        else:
                            stack.extend(x.children)
            f["bases"][cname] = bases
            body = st.child_by_field_name("body")
            if body is None:
                continue
            for m in body.children:
                if m.type in ("method_declaration", "constructor_declaration", "compact_constructor_declaration"):
                    mn = m.child_by_field_name("name")
                    name = _txt(mn) if mn is not None else _txt(nm)
                    syms.append({"name": name, "qualname": f"{cname}.{name}", "kind": "method", "start": _line(m),
                                 "end": _end(m), "class": cname, "exported": True})
                elif m.type == "enum_body_declarations":
                    for mm in m.children:
                        if mm.type == "method_declaration":
                            mn = mm.child_by_field_name("name")
                            syms.append({"name": _txt(mn), "qualname": f"{cname}.{_txt(mn)}", "kind": "method",
                                         "start": _line(mm), "end": _end(mm), "class": cname, "exported": True})
            types(body, cname)

    types(root, None)
    spans = sorted(syms, key=lambda s: (s["end"] - s["start"], s["kind"] != "method"))

    def owner_at(line):
        for s in spans:
            if s["start"] <= line <= s["end"]:
                return s["qualname"], (s["class"] if s["kind"] == "method" else s["qualname"])
        return "<module>", None

    def visit(n, o, c):
        t = n.type
        if t == "method_invocation":
            obj, name = n.child_by_field_name("object"), n.child_by_field_name("name")
            d = _txt(name) if obj is None else (f"{_dotted(obj)}.{_txt(name)}" if _dotted(obj) else None)
            if d:
                ow, cl = owner_at(_line(n))
                f["calls"].append({"owner": ow, "callee": d, "line": _line(n), "new": False, "class": cl})
        elif t == "object_creation_expression":
            ty = n.child_by_field_name("type")
            d = _dotted(ty)
            if d:
                ow, cl = owner_at(_line(n))
                f["calls"].append({"owner": ow, "callee": d, "line": _line(n), "new": True, "class": cl})
        elif t in ("type_identifier", "scoped_type_identifier"):
            ow, _ = owner_at(_line(n))
            f["type_refs"].append({"owner": ow, "name": _txt(n), "line": _line(n)})
            return False
        elif t == "field_access" or (t == "identifier" and n.parent is not None and n.parent.type == "field_access"):
            d = _dotted(n)
            if d and d.split(".")[0][:1].isupper():  # Constants.MAX  -> reference to class Constants
                ow, _ = owner_at(_line(n))
                f["type_refs"].append({"owner": ow, "name": d.split(".")[0], "line": _line(n)})
            return False if t == "field_access" else None
        return None

    _walk(root, visit, "<module>", None)


# -------------------------------------------------------------------------------------------------- Go
def _go(root, f):
    syms = f["symbols"]
    for st in root.children:
        t = st.type
        if t == "package_clause":
            ident = _child(st, "package_identifier")
            f["package"] = _txt(ident) if ident is not None else None
        elif t == "import_declaration":
            specs = []
            stack = [st]
            while stack:
                x = stack.pop()
                if x.type == "import_spec":
                    specs.append(x)
                else:
                    stack.extend(x.children)
            for sp in specs:
                path = sp.child_by_field_name("path")
                alias = sp.child_by_field_name("name")
                spec = _string_value(path)
                local = _txt(alias) if alias is not None else spec.rstrip("/").rsplit("/", 1)[-1]
                f["imports"].append({"kind": "go", "spec": spec, "line": _line(sp), "names": [],
                                     "namespace": None if local in ("_", ".") else local, "default": None,
                                     "dot": local == "."})
        elif t == "function_declaration":
            nm = st.child_by_field_name("name")
            syms.append({"name": _txt(nm), "qualname": _txt(nm), "kind": "function", "start": _line(st), "end": _end(st),
                         "class": None, "exported": _txt(nm)[:1].isupper()})
        elif t == "method_declaration":
            nm = st.child_by_field_name("name")
            recv = st.child_by_field_name("receiver")
            rtype = None
            if recv is not None:
                ids = []
                stack = [recv]
                while stack:
                    x = stack.pop()
                    if x.type == "type_identifier":
                        ids.append(_txt(x))
                    stack.extend(x.children)
                rtype = ids[0] if ids else None
            q = f"{rtype}.{_txt(nm)}" if rtype else _txt(nm)
            syms.append({"name": _txt(nm), "qualname": q, "kind": "method" if rtype else "function", "start": _line(st),
                         "end": _end(st), "class": rtype, "exported": _txt(nm)[:1].isupper()})
        elif t == "type_declaration":
            for sp in st.children:
                if sp.type in ("type_spec", "type_alias"):
                    nm = sp.child_by_field_name("name")
                    if nm is not None:
                        syms.append({"name": _txt(nm), "qualname": _txt(nm), "kind": "class", "start": _line(st),
                                     "end": _end(st), "class": None, "exported": _txt(nm)[:1].isupper()})
        elif t in ("var_declaration", "const_declaration"):
            names = []
            stack = [st]
            while stack:
                x = stack.pop()
                if x.type in ("var_spec", "const_spec"):
                    names += [c for c in x.children if c.type == "identifier"]
                else:
                    stack.extend(x.children)
            for nm in names:
                syms.append({"name": _txt(nm), "qualname": _txt(nm), "kind": "variable", "start": _line(st),
                             "end": _end(st), "class": None, "exported": _txt(nm)[:1].isupper()})
        elif t != "comment":
            f["module_stmts"].append({"start": _line(st), "end": _end(st), "benign": False})

    spans = sorted(syms, key=lambda s: (s["end"] - s["start"], s["kind"] != "method"))

    def owner_at(line):
        for s in spans:
            if s["start"] <= line <= s["end"]:
                return s["qualname"], s["class"]
        return "<module>", None

    def visit(n, o, c):
        if n.type == "call_expression":
            d = _dotted(n.child_by_field_name("function"))
            if d:
                ow, cl = owner_at(_line(n))
                f["calls"].append({"owner": ow, "callee": d, "line": _line(n), "new": False, "class": cl})
        elif n.type == "composite_literal":
            d = _dotted(n.child_by_field_name("type"))
            if d:
                ow, cl = owner_at(_line(n))
                f["calls"].append({"owner": ow, "callee": d, "line": _line(n), "new": True, "class": cl})
        elif n.type == "qualified_type" or n.type == "type_identifier":
            ow, _ = owner_at(_line(n))
            f["type_refs"].append({"owner": ow, "name": _dotted(n) or _txt(n), "line": _line(n)})
            return False
        elif n.type == "selector_expression":
            d = _dotted(n)
            if d and n.parent is not None and n.parent.type != "call_expression":
                ow, _ = owner_at(_line(n))
                f["type_refs"].append({"owner": ow, "name": d, "line": _line(n)})
        return None

    _walk(root, visit, "<module>", None)


# ================================================================================== regex fallback
_JS_IMPORTS = [
    (re.compile(r"""\bimport\s+([\w*\s{},$]+?)\s+from\s+['"]([^'"\n]+)['"]"""), "from"),
    (re.compile(r"""\bimport\s+['"]([^'"\n]+)['"]"""), "bare"),
    (re.compile(r"""\bexport\s+(?:\*(?:\s+as\s+\w+)?|\{[^}]*\})\s+from\s+['"]([^'"\n]+)['"]"""), "bare"),
    (re.compile(r"""\b(?:const|let|var)\s+([\w$]+)\s*=\s*require\(\s*['"]([^'"\n]+)['"]\s*\)"""), "require"),
    (re.compile(r"""\bimport\(\s*['"]([^'"\n]+)['"]\s*\)"""), "bare"),
]
_JS_FUNC = re.compile(r"^\s*(?:export\s+)?(?:default\s+)?(?:async\s+)?function\s*\*?\s*([A-Za-z_$][\w$]*)|"
                      r"^\s*(?:export\s+)?(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=\s*(?:async\s*)?(?:function|\([^)]*\)\s*=>|[\w$]+\s*=>)", re.M)
_JS_CLASS = re.compile(r"^\s*(?:export\s+)?(?:default\s+)?(?:abstract\s+)?class\s+([A-Za-z_$][\w$]*)", re.M)
_JAVA_IMPORT = re.compile(r"^\s*import\s+(static\s+)?([\w.]+?)(\.\*)?\s*;", re.M)
_JAVA_PACKAGE = re.compile(r"^\s*package\s+([\w.]+)\s*;", re.M)
_JAVA_TYPE = re.compile(r"\b(?:class|interface|enum|record)\s+([A-Za-z_]\w*)")
_GO_IMPORT = re.compile(r'^\s*(?:import\s+)?(?:([\w.]+)\s+)?"([^"]+)"\s*$', re.M)
_GO_FUNC = re.compile(r"^func\s+(?:\(\s*\w*\s*\*?(\w+)[^)]*\)\s*)?(\w+)", re.M)
_CALL = re.compile(r"\b((?:[A-Za-z_$][\w$]*\.)*[A-Za-z_$][\w$]*)\s*\(")


def _ln(text, pos):
    return text.count("\n", 0, pos) + 1


def _extract_regex(path: str, text: str, lang: str) -> dict:
    f = _empty(text, lang)
    if lang in ("javascript", "typescript", "tsx"):
        for pat, kind in _JS_IMPORTS:
            for m in pat.finditer(text):
                imp = {"kind": "js", "line": _ln(text, m.start()), "names": [], "namespace": None, "default": None}
                if kind == "from":
                    clause, imp["spec"] = m.group(1), m.group(2)
                    ns = re.search(r"\*\s+as\s+([\w$]+)", clause)
                    if ns:
                        imp["namespace"] = ns.group(1)
                    br = re.search(r"\{([^}]*)\}", clause)
                    if br:
                        for part in br.group(1).split(","):
                            bits = part.strip().split(" as ")
                            if bits[0].strip():
                                imp["names"].append([bits[0].strip(), bits[-1].strip()])
                    dflt = re.match(r"\s*([\w$]+)\s*(?:,|$)", clause)
                    if dflt:
                        imp["default"] = dflt.group(1)
                elif kind == "require":
                    imp["namespace"], imp["spec"] = m.group(1), m.group(2)
                else:
                    imp["spec"] = m.group(1)
                f["imports"].append(imp)
        for m in _JS_FUNC.finditer(text):
            n = m.group(1) or m.group(2)
            f["symbols"].append({"name": n, "qualname": n, "kind": "function", "start": _ln(text, m.start()),
                                 "end": _ln(text, m.start()), "class": None, "exported": "export" in m.group(0)})
        for m in _JS_CLASS.finditer(text):
            f["symbols"].append({"name": m.group(1), "qualname": m.group(1), "kind": "class", "start": _ln(text, m.start()),
                                 "end": _ln(text, m.start()), "class": None, "exported": "export" in m.group(0)})
    elif lang == "java":
        pk = _JAVA_PACKAGE.search(text)
        f["package"] = pk.group(1) if pk else None
        for m in _JAVA_IMPORT.finditer(text):
            f["imports"].append({"kind": "java", "spec": m.group(2), "wildcard": bool(m.group(3)), "static": bool(m.group(1)),
                                 "line": _ln(text, m.start()), "names": [], "namespace": None, "default": None})
        for m in _JAVA_TYPE.finditer(text):
            f["symbols"].append({"name": m.group(1), "qualname": m.group(1), "kind": "class", "start": _ln(text, m.start()),
                                 "end": _ln(text, m.start()), "class": None, "exported": True})
        for m in re.finditer(r"\b([A-Z]\w*)\b", text):
            f["type_refs"].append({"owner": "<module>", "name": m.group(1), "line": _ln(text, m.start())})
    elif lang == "go":
        pk = re.search(r"^\s*package\s+(\w+)", text, re.M)
        f["package"] = pk.group(1) if pk else None
        block = re.search(r"import\s*\(([^)]*)\)", text, re.S)
        chunks = [block.group(1)] if block else []
        chunks += [m.group(0) for m in re.finditer(r'^import\s+(?:[\w.]+\s+)?"[^"]+"', text, re.M)]
        for ch in chunks:
            for m in _GO_IMPORT.finditer(ch):
                local = m.group(1) or m.group(2).rsplit("/", 1)[-1]
                f["imports"].append({"kind": "go", "spec": m.group(2), "line": _ln(text, text.find(m.group(2))), "names": [],
                                     "namespace": None if local in ("_", ".") else local, "default": None})
        for m in _GO_FUNC.finditer(text):
            rt, n = m.group(1), m.group(2)
            f["symbols"].append({"name": n, "qualname": f"{rt}.{n}" if rt else n, "kind": "method" if rt else "function",
                                 "start": _ln(text, m.start()), "end": _ln(text, m.start()), "class": rt, "exported": n[:1].isupper()})
    for m in _CALL.finditer(text):
        d = m.group(1)
        if d.split(".")[-1] not in ("if", "for", "while", "switch", "return", "function", "catch", "require", "import"):
            f["calls"].append({"owner": "<module>", "callee": d, "line": _ln(text, m.start()), "new": False, "class": None})
    return f
