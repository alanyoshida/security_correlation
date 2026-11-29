// Runs the integration test in a downloaded copy of VS Code, twice:
//   main     the repository as workspace, with the project's .venv (the server starts);
//   missing  a copy of the ontology folder whose settings point to a Python without cogl.
//   with-yaml  the repository again, with Red Hat's YAML extension installed in the test
//              copy of VS Code only, to check that an error is reported once (step 9).
import { spawnSync } from "child_process";
import * as fs from "fs";
import * as os from "os";
import * as path from "path";
import { downloadAndUnzipVSCode, resolveCliArgsFromVSCodeExecutablePath, runTests } from "@vscode/test-electron";

async function main() {
  const extensionDevelopmentPath = path.resolve(__dirname, "../..");
  const extensionTestsPath = path.resolve(__dirname, "./suite");
  const repository = path.resolve(extensionDevelopmentPath, "../..");

  await runTests({
    extensionDevelopmentPath,
    extensionTestsPath,
    launchArgs: [repository, "--disable-extensions"],
    extensionTestsEnv: { COGL_TEST_MODE: "main" },
  });

  const vscodeExecutablePath = await downloadAndUnzipVSCode();
  const [cli, ...cliArgs] = resolveCliArgsFromVSCodeExecutablePath(vscodeExecutablePath);
  const install = spawnSync(cli, [...cliArgs, "--install-extension", "redhat.vscode-yaml"], { encoding: "utf-8", stdio: "inherit" });
  if (install.status !== 0) {
    throw new Error("could not install redhat.vscode-yaml in the test copy of VS Code");
  }
  await runTests({
    vscodeExecutablePath,
    extensionDevelopmentPath,
    extensionTestsPath,
    launchArgs: [repository],
    extensionTestsEnv: { COGL_TEST_MODE: "with-yaml" },
  });

  const folder = fs.mkdtempSync(path.join(os.tmpdir(), "cogl-missing-"));
  fs.cpSync(path.join(repository, "ontology"), path.join(folder, "ontology"), { recursive: true });
  fs.mkdirSync(path.join(folder, ".vscode"));
  fs.writeFileSync(path.join(folder, ".vscode", "settings.json"), JSON.stringify({ "cogl.pythonPath": "/usr/bin/python3" }));
  try {
    await runTests({
      extensionDevelopmentPath,
      extensionTestsPath,
      launchArgs: [folder, "--disable-extensions"],
      extensionTestsEnv: { COGL_TEST_MODE: "missing" },
    });
  } finally {
    fs.rmSync(folder, { recursive: true, force: true });
  }
}

main().catch((error) => {
  console.error("COGL extension test failed:", error);
  process.exit(1);
});
