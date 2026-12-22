// Blast Radius for VS Code: a status-bar badge with the risk of your last save,
// plus "what breaks if I change this?" commands. Talks only to the local app (`blast serve`).
import * as path from "path";
import * as vscode from "vscode";

interface EventRow { seq: number; kind: string; label: string; level: string; score: number; affected: number }
interface Report {
  risk: { level: string; score: number };
  impact: { affected_count: number; direct: string[]; indirect: string[] };
  tests: { to_run: string[] };
  explanation: { headline: string; what_to_do?: string[] };
}

const ICON: Record<string, string> = { Low: "$(pass)", Moderate: "$(info)", High: "$(warning)", Critical: "$(error)" };
let bar: vscode.StatusBarItem;
let projectId: string | undefined;
let lastSeq = 0;
let output: vscode.OutputChannel;

const server = () => vscode.workspace.getConfiguration("blastRadius").get<string>("serverUrl", "http://127.0.0.1:8765").replace(/\/$/, "");

async function call<T>(method: string, url: string, body?: unknown): Promise<T> {
  const res = await fetch(server() + "/api/v2" + url, {
    method, headers: body ? { "content-type": "application/json" } : undefined, body: body ? JSON.stringify(body) : undefined,
  });
  if (!res.ok) throw new Error(((await res.json().catch(() => ({}))) as { detail?: string }).detail || res.statusText);
  return (await res.json()) as T;
}

function root(): string | undefined {
  return vscode.workspace.workspaceFolders?.[0]?.uri.fsPath;
}

async function connect(): Promise<string | undefined> {
  const folder = root();
  if (!folder) return undefined;
  try {
    const p = await call<{ id: string }>("POST", "/projects", { source: "folder", path: folder });
    projectId = p.id;
    const [latest] = await call<EventRow[]>("GET", `/projects/${p.id}/events?limit=1`);
    lastSeq = latest?.seq ?? 0;
    show(latest);
    return p.id;
  } catch {
    projectId = undefined;
    bar.text = "$(circle-slash) Blast Radius: offline";
    bar.tooltip = "Start the local app with `blast serve`, then click to retry.";
    bar.command = "blastRadius.openDashboard";
    bar.show();
    return undefined;
  }
}

function show(e?: EventRow) {
  if (!e || e.kind === "initial") {
    bar.text = "$(pulse) Blast Radius: ready";
    bar.tooltip = "Save a file to see what it could affect.";
  } else {
    bar.text = `${ICON[e.level] ?? ""} ${e.level} ${Math.round(e.score)} · ${e.affected} files`;
    bar.tooltip = `${e.label}\nClick to open the dashboard.`;
  }
  bar.command = "blastRadius.openDashboard";
  bar.show();
}

// The app watches the folder itself; after a save we just wait for its new event.
async function afterSave() {
  if (!projectId && !(await connect())) return;
  for (let i = 0; i < 10; i++) {
    await new Promise((r) => setTimeout(r, 600));
    try {
      const [latest] = await call<EventRow[]>("GET", `/projects/${projectId}/events?limit=1`);
      if (latest && latest.seq > lastSeq) {
        lastSeq = latest.seq;
        show(latest);
        if (latest.level === "High" || latest.level === "Critical") {
          const pick = await vscode.window.showWarningMessage(`${latest.level} risk: this save can affect ${latest.affected} files.`, "Show me");
          if (pick) vscode.commands.executeCommand("blastRadius.openDashboard");
        }
        return;
      }
    } catch {
      projectId = undefined;
      return;
    }
  }
}

function relPath(doc: vscode.TextDocument): string | undefined {
  const folder = root();
  if (!folder) return undefined;
  const rel = path.relative(folder, doc.uri.fsPath);
  return rel.startsWith("..") ? undefined : rel.split(path.sep).join("/");
}

async function whatIf(kind: "file" | "function") {
  const editor = vscode.window.activeTextEditor;
  if (!editor) return;
  const rel = relPath(editor.document);
  if (!rel) return void vscode.window.showInformationMessage("This file is outside the open folder.");
  if (!projectId && !(await connect())) return void vscode.window.showErrorMessage("Blast Radius app is not running. Start it with `blast serve`.");
  const body: { files: string[]; symbols: string[] } = { files: [], symbols: [] };
  if (kind === "file") body.files = [rel];
  else {
    const line = editor.selection.active.line + 1;
    const fns = await call<{ id: string; line: number; end: number }[]>("GET", `/projects/${projectId}/functions?path=${encodeURIComponent(rel)}`);
    const inside = fns.filter((f) => f.line <= line && line <= f.end).sort((a, b) => a.end - a.line - (b.end - b.line))[0];
    if (!inside) return void vscode.window.showInformationMessage("Put the cursor inside a function first.");
    body.symbols = [inside.id];
  }
  const r = await call<Report>("POST", `/projects/${projectId}/impact`, body);
  output.clear();
  output.appendLine(r.explanation.headline);
  output.appendLine("");
  output.appendLine(`Directly affected (${r.impact.direct.length}): ${r.impact.direct.join(", ") || "none"}`);
  output.appendLine(`Indirectly affected (${r.impact.indirect.length}): ${r.impact.indirect.join(", ") || "none"}`);
  output.appendLine(`Tests to run: ${r.tests.to_run.join(", ") || "none found"}`);
  for (const step of r.explanation.what_to_do ?? []) output.appendLine(`• ${step}`);
  output.show(true);
}

export function activate(ctx: vscode.ExtensionContext) {
  bar = vscode.window.createStatusBarItem(vscode.StatusBarAlignment.Left, 50);
  output = vscode.window.createOutputChannel("Blast Radius");
  ctx.subscriptions.push(
    bar, output,
    vscode.workspace.onDidSaveTextDocument(() => void afterSave()),
    vscode.commands.registerCommand("blastRadius.openDashboard", async () => {
      if (!projectId) await connect();
      vscode.env.openExternal(vscode.Uri.parse(server() + (projectId ? `/#/p/${projectId}` : "/")));
    }),
    vscode.commands.registerCommand("blastRadius.whatIfFile", () => whatIf("file").catch((e) => vscode.window.showErrorMessage(String(e.message ?? e)))),
    vscode.commands.registerCommand("blastRadius.whatIfFunction", () => whatIf("function").catch((e) => vscode.window.showErrorMessage(String(e.message ?? e)))),
  );
  void connect();
}

export function deactivate() {}
