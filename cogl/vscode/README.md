# COGL extension for VS Code

Starts the COGL language server (`python -m cogl.lsp`) for the COGL files of the
workspace: `**/ontology.yaml`, `**/adapters/*.yaml`, `**/patterns/*.yaml`. The
server gives live errors and style warnings, completion, hover documentation and
go to definition. The extension also adds two commands: **COGL: validar pasta da
ontologia** and **COGL: abrir documentação**.

## Build and install

From the repository root, with the project's virtual environment created
(`docs/spike/ambiente.md`):

```bash
cd cogl/vscode && npm install && npm run package
```

```bash
code --install-extension cogl/vscode/cogl-0.1.0.vsix
```

Settings: `cogl.pythonPath` (default `${workspaceFolder}/.venv/bin/python`),
`cogl.filePatterns`, `cogl.docsUrl` (default `http://127.0.0.1:8000`, the address
of `mkdocs serve` run in `cogl/`).

The extension does not register the COGL grammars in Red Hat's YAML extension,
so an error is never reported twice.

## Automated check

`npm test` (in `cogl/vscode/`, with the project's `.venv` created) downloads a copy
of VS Code into `.vscode-test/` (out of git) and runs the steps below through the
editor API, in three runs: the repository with the project's interpreter; the
repository again with Red Hat's YAML extension installed in that test copy only
(step 9); and a copy of the ontology folder with an interpreter that lacks cogl
(step 12). Edits are made in memory and reverted, nothing is saved. Step 11 only
checks that the command exists, since running it would open a browser. A VS Code
window opens for a few seconds in each run.

## Manual check

The same steps by hand, for when the automated check cannot run.

1. Open `ontology/ontology.yaml`. The Problems panel shows no error, and the
   COGL output channel shows the server started.
2. In a type, add the line `storge: graph`. Within a second, `storge` is
   underlined with the message that suggests `storage`. Remove the line: the
   underline disappears without saving.
3. On a new line inside a type, trigger completion (Ctrl+Space): `is_a`,
   `abstract`, `attributes` and `rules` are offered, each with its description.
4. After `storage: ` trigger completion: `graph`, `facts` and `events`.
5. Hover `single_source` (in `HAS_ADDRESS`): the description, "própria da
   COGL" (COGL's own) and a link to the reference appear.
6. Open `ontology/patterns/T1071.yaml`. Hover `Workload`: description, the chain
   `Workload → Compute → Resource`, storage `graph` and the properties.
7. In the same file, go to the definition of `USES_IDENTITY` (F12):
   `ontology.yaml` opens at `- name: USES_IDENTITY`.
8. Back in `ontology.yaml`, add a type `Laptop: {is_a: Compute}` without
   saving; in the pattern, type `from: Lap` and trigger completion: `Laptop`
   is offered. Undo the change.
9. With Red Hat's YAML extension also enabled, repeat step 2: the error appears
   once in the Problems panel.
10. Run **COGL: validar pasta da ontologia** from the command palette: the
    result appears in the COGL output, with the counts and the warnings.
11. Run **COGL: abrir documentação** with `mkdocs serve` running in `cogl/`:
    the site opens in the browser.
12. Set `cogl.pythonPath` to `/usr/bin/python3` (no cogl package) and reload
    the window: a warning tells how to install the package, and the files stay
    editable as plain YAML. Restore the setting.
