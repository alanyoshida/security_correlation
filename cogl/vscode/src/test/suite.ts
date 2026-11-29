// Integration test of the COGL extension, run inside VS Code by runTest.ts.
// Follows the manual check of README.md through the editor API. Edits are made in
// memory and reverted; no file is saved.
import * as assert from "assert";
import * as path from "path";
import * as vscode from "vscode";

const EXTENSION_ID = "security-context-graph.cogl";
const TIMEOUT_MS = 20000;

function log(message: string) {
  console.log(`[cogl-test] ${message}`);
}

async function waitFor<T>(what: string, probe: () => T | undefined | Promise<T | undefined>): Promise<T> {
  const start = Date.now();
  while (Date.now() - start < TIMEOUT_MS) {
    const value = await probe();
    if (value !== undefined && value !== null && value !== false) {
      return value as T;
    }
    await new Promise((resolve) => setTimeout(resolve, 200));
  }
  throw new Error(`timed out waiting for ${what}`);
}

function root(): string {
  return vscode.workspace.workspaceFolders![0].uri.fsPath;
}

async function open(relative: string): Promise<vscode.TextEditor> {
  const document = await vscode.workspace.openTextDocument(path.join(root(), relative));
  return vscode.window.showTextDocument(document);
}

function lineOf(document: vscode.TextDocument, text: string, from = 0): number {
  for (let i = from; i < document.lineCount; i++) {
    if (document.lineAt(i).text.includes(text)) {
      return i;
    }
  }
  throw new Error(`line with ${JSON.stringify(text)} not found in ${document.fileName}`);
}

function positionOf(document: vscode.TextDocument, text: string, from = 0, offset = 0): vscode.Position {
  const line = lineOf(document, text, from);
  return new vscode.Position(line, document.lineAt(line).text.indexOf(text) + offset);
}

async function insertLine(editor: vscode.TextEditor, afterLine: number, text: string) {
  await editor.edit((edit) => edit.insert(new vscode.Position(afterLine + 1, 0), text + "\n"));
}

async function revert(editor: vscode.TextEditor) {
  await vscode.window.showTextDocument(editor.document);
  await vscode.commands.executeCommand("workbench.action.files.revert");
}

async function completionLabels(document: vscode.TextDocument, position: vscode.Position): Promise<string[]> {
  const list = await vscode.commands.executeCommand<vscode.CompletionList>(
    "vscode.executeCompletionItemProvider", document.uri, position);
  return list.items.map((item) => (typeof item.label === "string" ? item.label : item.label.label));
}

async function hoverText(document: vscode.TextDocument, position: vscode.Position): Promise<string> {
  const hovers = await vscode.commands.executeCommand<vscode.Hover[]>("vscode.executeHoverProvider", document.uri, position);
  return hovers
    .flatMap((hover) => hover.contents)
    .map((content) => (typeof content === "string" ? content : (content as vscode.MarkdownString).value))
    .join("\n");
}

function errors(uri: vscode.Uri): vscode.Diagnostic[] {
  return vscode.languages.getDiagnostics(uri).filter((d) => d.severity === vscode.DiagnosticSeverity.Error);
}

async function mainChecks(api: { serverStarted: boolean }) {
  assert.ok(api.serverStarted, "the language server did not start");

  // 1. The ontology opens with no error.
  const ontology = await open("ontology/ontology.yaml");
  const doc = ontology.document;
  await waitFor("the server to look at the ontology", async () => (await completionLabels(doc, new vscode.Position(0, 0)), true));
  await new Promise((resolve) => setTimeout(resolve, 1000));
  assert.deepStrictEqual(errors(doc.uri).map((d) => d.message), []);
  log("1 ontology opens with no error");

  // 2. A misspelled keyword is underlined with the suggestion, and the underline goes away.
  const image = lineOf(doc, "  Image:");
  await insertLine(ontology, image, "    storge: graph");
  const found = await waitFor("the storge diagnostic", () =>
    errors(doc.uri).find((d) => d.message.includes("storge") && d.message.includes("did you mean 'storage'")));
  assert.strictEqual(doc.getText(found.range), "storge");
  await ontology.edit((edit) => edit.delete(doc.lineAt(image + 1).rangeIncludingLineBreak));
  await waitFor("the storge diagnostic to go away", () => !errors(doc.uri).some((d) => d.message.includes("storge")));
  log("2 misspelled key underlined with the suggestion, cleared without saving");

  // 3. Keywords of a new type, and none already written in the block.
  const cluster = lineOf(doc, "  Cluster: {is_a: Compute}");
  await insertLine(ontology, cluster, "  Tablet:");
  await insertLine(ontology, cluster + 1, "    ");
  const keys = await completionLabels(doc, new vscode.Position(cluster + 2, 4));
  for (const key of ["is_a", "abstract", "attributes", "rules"]) {
    assert.ok(keys.includes(key), `completion of a new type misses ${key}: ${keys.join(", ")}`);
  }
  await revert(ontology);
  await insertLine(ontology, image, "    ");
  const imageKeys = await completionLabels(doc, new vscode.Position(image + 1, 4));
  assert.ok(!imageKeys.includes("storage") && !imageKeys.includes("attributes"),
    `completion repeats keys already in Image: ${imageKeys.join(", ")}`);
  await revert(ontology);
  log("3 completion of a type's keywords, without repeating the ones already written");

  // 4. Values of storage.
  const storage = positionOf(doc, "storage: graph", image, "storage: ".length);
  const values = await completionLabels(doc, storage);
  for (const value of ["graph", "facts", "events"]) {
    assert.ok(values.includes(value), `completion of storage misses ${value}: ${values.join(", ")}`);
  }
  log("4 completion of storage values");

  // 5. Hover of a keyword.
  const keywordHover = await hoverText(doc, positionOf(doc, "single_source", 0, 2));
  assert.ok(keywordHover.includes("reference/ontology/#single_source"), `hover of single_source: ${keywordHover}`);
  log("5 hover of single_source with the reference link");

  // 6. Hover of a type in a pattern.
  const pattern = await open("ontology/patterns/T1071.yaml");
  const typeHover = await hoverText(pattern.document, positionOf(pattern.document, "from: Workload", 0, "from: W".length));
  for (const part of ["Workload", "Compute", "Resource", "graph"]) {
    assert.ok(typeHover.includes(part), `hover of Workload misses ${part}: ${typeHover}`);
  }
  log("6 hover of Workload with its lineage and storage");

  // 7. Go to the definition of a relationship.
  const locations = await vscode.commands.executeCommand<(vscode.Location | vscode.LocationLink)[]>(
    "vscode.executeDefinitionProvider", pattern.document.uri,
    positionOf(pattern.document, "USES_IDENTITY", 0, 2));
  assert.ok(locations.length > 0, "no definition of USES_IDENTITY");
  const target = locations[0] as vscode.Location & vscode.LocationLink;
  const uri = target.uri ?? target.targetUri;
  const range = target.range ?? target.targetRange;
  assert.strictEqual(path.basename(uri.fsPath), "ontology.yaml");
  assert.ok(doc.lineAt(range.start.line).text.includes("name: USES_IDENTITY"),
    `definition at line ${range.start.line}: ${doc.lineAt(range.start.line).text}`);
  log("7 definition of USES_IDENTITY in ontology.yaml");

  // 8. A type added to the open ontology, unsaved, is offered in the pattern.
  const ontologyAgain = await vscode.window.showTextDocument(doc);
  await insertLine(ontologyAgain, lineOf(doc, "  Cluster: {is_a: Compute}"), "  Laptop: {is_a: Compute}");
  const from = positionOf(pattern.document, "from: Workload");
  const patternAgain = await vscode.window.showTextDocument(pattern.document);
  await patternAgain.edit((edit) => edit.replace(new vscode.Range(from.translate(0, "from: ".length), from.translate(0, "from: Workload".length)), "Lap"));
  const offered = await waitFor("Laptop in the completion", async () => {
    const labels = await completionLabels(pattern.document, from.translate(0, "from: Lap".length));
    return labels.includes("Laptop") ? labels : undefined;
  });
  assert.ok(offered.includes("Laptop"));
  await revert(patternAgain);
  await revert(ontologyAgain);
  log("8 unsaved type of the ontology offered in the pattern");

  // 10. Validate the ontology folder from the command.
  const result = await vscode.commands.executeCommand<{ code: number; output: string }>("cogl.validateFolder");
  assert.ok(result, "the validate command returned nothing");
  assert.strictEqual(result.code, 0, result.output);
  assert.ok(result.output.includes("ok: 27 types, 16 relationships"), result.output);
  log("10 validate command: " + result.output.trim().split("\n").pop());

  // 11. The docs command exists (running it would open a browser).
  const commands = await vscode.commands.getCommands(true);
  assert.ok(commands.includes("cogl.openDocs"), "cogl.openDocs is not registered");
  log("11 open docs command registered");
}

async function missingChecks(api: { serverStarted: boolean }) {
  // 12. Without the cogl package the server does not start and the file stays editable.
  assert.strictEqual(api.serverStarted, false, "the server started with a Python without cogl");
  const editor = await open("ontology/ontology.yaml");
  await editor.edit((edit) => edit.insert(new vscode.Position(0, 0), "# edited\n"));
  assert.ok(editor.document.lineAt(0).text === "# edited");
  await revert(editor);
  log("12 without the package: no server, file still editable");
}

async function withYamlChecks(api: { serverStarted: boolean }) {
  // 9. With Red Hat's YAML extension active, an error is reported once.
  assert.ok(api.serverStarted, "the language server did not start");
  const yaml = vscode.extensions.getExtension("redhat.vscode-yaml");
  assert.ok(yaml, "redhat.vscode-yaml is not installed in the test copy of VS Code");
  await yaml.activate();
  const editor = await open("ontology/ontology.yaml");
  const doc = editor.document;
  await new Promise((resolve) => setTimeout(resolve, 3000));
  await insertLine(editor, lineOf(doc, "  Image:"), "    storge: graph");
  await waitFor("the storge diagnostic", () => errors(doc.uri).find((d) => d.message.includes("storge")));
  await new Promise((resolve) => setTimeout(resolve, 3000));
  const about = vscode.languages.getDiagnostics(doc.uri).filter((d) => doc.getText(d.range).includes("storge"));
  assert.strictEqual(about.length, 1, `storge reported ${about.length} times: ${about.map((d) => `${d.source}: ${d.message}`).join(" | ")}`);
  await revert(editor);
  log("9 with Red Hat's YAML extension the error is reported once (source " + about[0].source + ")");
}

export async function run(): Promise<void> {
  const extension = vscode.extensions.getExtension(EXTENSION_ID);
  assert.ok(extension, `extension ${EXTENSION_ID} not found`);
  const api = await extension.activate();
  if (process.env.COGL_TEST_MODE === "missing") {
    await missingChecks(api);
  } else if (process.env.COGL_TEST_MODE === "with-yaml") {
    await withYamlChecks(api);
  } else {
    await mainChecks(api);
  }
}
