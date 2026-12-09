// VS Code client of the COGL language server (python -m cogl.lsp).
//
// The server does the work: diagnostics, completion, hover and go to definition.
// This extension only finds the Python interpreter, starts the server for the
// COGL files and adds two commands.
import { execFile } from "child_process";
import * as path from "path";
import * as vscode from "vscode";
import { LanguageClient, LanguageClientOptions, ServerOptions, TransportKind } from "vscode-languageclient/node";

let client: LanguageClient | undefined;

// What the extension exposes to other extensions and to its integration test.
export interface CoglApi {
  serverStarted: boolean;
}
const api: CoglApi = { serverStarted: false };
let output: vscode.LogOutputChannel;

function settings() {
  return vscode.workspace.getConfiguration("cogl");
}

function workspaceFolder(): string | undefined {
  return vscode.workspace.workspaceFolders?.[0]?.uri.fsPath;
}

function pythonPath(): string {
  const configured = settings().get<string>("pythonPath") || "python3";
  return configured.replace("${workspaceFolder}", workspaceFolder() ?? "");
}

function filePatterns(): string[] {
  return settings().get<string[]>("filePatterns") ?? ["**/ontology.yaml", "**/adapters/*.yaml", "**/patterns/*.yaml"];
}

type Grammar = { kind: string; schema: string; files: string[] };

function grammars(): Grammar[] {
  const list = settings().get<Grammar[]>("grammars") ?? [];
  return list.filter((g) => g && typeof g.kind === "string" && typeof g.schema === "string" && Array.isArray(g.files));
}

function run(command: string, args: string[], cwd?: string): Promise<{ code: number; stdout: string; stderr: string }> {
  return new Promise((resolve) => {
    execFile(command, args, { cwd }, (error, stdout, stderr) => {
      const code = error ? (typeof error.code === "number" ? error.code : 1) : 0;
      resolve({ code, stdout, stderr });
    });
  });
}

async function serverAvailable(python: string): Promise<boolean> {
  const result = await run(python, ["-c", "import cogl.lsp"]);
  return result.code === 0;
}

async function startClient(context: vscode.ExtensionContext) {
  const python = pythonPath();
  if (!(await serverAvailable(python))) {
    vscode.window.showWarningMessage(
      `COGL: the interpreter ${python} does not have the cogl package with the language server. ` +
        "Install it with: .venv/bin/pip install -e './cogl[lsp]' (or set cogl.pythonPath). " +
        "The files stay editable as plain YAML."
    );
    return;
  }
  const serverOptions: ServerOptions = {
    command: python,
    args: ["-m", "cogl.lsp"],
    transport: TransportKind.stdio,
    options: { cwd: workspaceFolder() },
  };
  const clientOptions: LanguageClientOptions = {
    documentSelector: [...filePatterns(), ...grammars().flatMap((g) => g.files)]
      .map((pattern) => ({ scheme: "file", language: "yaml", pattern })),
    initializationOptions: { filePatterns: filePatterns(), docsUrl: settings().get<string>("docsUrl"), grammars: grammars() },
    outputChannel: output,
  };
  client = new LanguageClient("cogl", "COGL language server", serverOptions, clientOptions);
  context.subscriptions.push(client);
  await client.start();
  api.serverStarted = true;
}

async function validateFolder(): Promise<{ code: number; output: string } | undefined> {
  const root = workspaceFolder();
  if (!root) {
    vscode.window.showErrorMessage("COGL: open the project folder first.");
    return;
  }
  const candidates = await vscode.workspace.findFiles("**/ontology.yaml", "**/{node_modules,.venv,tests,experiments}/**", 10);
  if (candidates.length === 0) {
    vscode.window.showErrorMessage("COGL: no ontology.yaml found in the workspace.");
    return;
  }
  let folder = path.dirname(candidates[0].fsPath);
  if (candidates.length > 1) {
    const picked = await vscode.window.showQuickPick(
      candidates.map((uri) => path.relative(root, path.dirname(uri.fsPath)) || "."),
      { placeHolder: "Ontology folder to validate" }
    );
    if (!picked) {
      return;
    }
    folder = path.join(root, picked);
  }
  const result = await run(pythonPath(), ["-m", "cogl.cli", "validate", folder, "--lint"], root);
  output.appendLine(`$ cogl validate ${path.relative(root, folder) || "."} --lint`);
  output.append(result.stdout + result.stderr);
  output.show(true);
  if (result.code === 0) {
    vscode.window.showInformationMessage("COGL: the ontology folder is valid.");
  } else {
    vscode.window.showErrorMessage("COGL: the ontology folder has errors; see the COGL output and the Problems panel.");
  }
  return { code: result.code, output: result.stdout + result.stderr };
}

async function openDocs() {
  const url = settings().get<string>("docsUrl") || "http://127.0.0.1:8000";
  await vscode.env.openExternal(vscode.Uri.parse(url));
}

export async function activate(context: vscode.ExtensionContext): Promise<CoglApi> {
  output = vscode.window.createOutputChannel("COGL", { log: true });
  context.subscriptions.push(
    output,
    vscode.commands.registerCommand("cogl.validateFolder", validateFolder),
    vscode.commands.registerCommand("cogl.openDocs", openDocs)
  );
  await startClient(context);
  return api;
}

export async function deactivate() {
  if (client) {
    await client.stop();
  }
}
