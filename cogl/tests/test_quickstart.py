"""The quick start works as written: its commands and its minimal ontology, in a temporary folder.

The page is followed block by block: a YAML block with `file=` is saved where
the page says, and each command of a block marked to run is run with bash and
must print what the page shows. By default the environment of the page
(`.venv/bin/...`) is the one running the tests. With COGL_QUICKSTART_INSTALL=1
the install block runs too: the package is copied to the folder, a new virtual
environment is made there and the rest of the page uses it (slower; needs the
packages from the network or the pip cache).
"""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from cogl import docpages

PACKAGE = Path(__file__).resolve().parent.parent
ROOT = PACKAGE.parent
PAGE = PACKAGE / "docs" / "quickstart.md"
INSTALL = os.environ.get("COGL_QUICKSTART_INSTALL") == "1"


def run(command, cwd, bin_dir=None):
    if bin_dir:
        command = command.replace(".venv/bin/", f"{bin_dir}/")
    result = subprocess.run(["bash", "-c", command], cwd=cwd, capture_output=True, text=True,
                            env={**os.environ, "PIP_DISABLE_PIP_VERSION_CHECK": "1"})
    return result.returncode, (result.stdout + result.stderr).strip("\n")


class QuickStart(unittest.TestCase):
    def setUp(self):
        self.text = PAGE.read_text(encoding="utf-8")
        self.tmp = tempfile.TemporaryDirectory()
        self.folder = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_page_has_the_steps(self):
        install = docpages.sessions(self.text, "install")
        self.assertEqual([c for c, _ in install],
                         ["python3 -m venv .venv", ".venv/bin/pip install -r requirements.txt"])
        files = [b.file for b in docpages.examples(self.text)]
        self.assertEqual(files, ["minha-ontologia/ontology.yaml"])
        commands = [c for c, _ in docpages.sessions(self.text)]
        self.assertIn(".venv/bin/cogl validate minha-ontologia", commands)

    def test_follow_the_page(self):
        bin_dir = None
        if INSTALL:
            shutil.copy(ROOT / "requirements.txt", self.folder)
            (self.folder / "cogl").mkdir()
            for name in ("pyproject.toml", "README.md"):
                shutil.copy(PACKAGE / name, self.folder / "cogl")
            shutil.copytree(PACKAGE / "src", self.folder / "cogl" / "src",
                            ignore=shutil.ignore_patterns("*.egg-info", "__pycache__"))
            for command, _ in docpages.sessions(self.text, "install"):
                code, output = run(command, self.folder)
                self.assertEqual(code, 0, f"{command}\n{output}")
        else:
            bin_dir = Path(sys.executable).parent
            if not (bin_dir / "cogl").exists():
                self.skipTest(f"no cogl command next to {sys.executable}")
        steps = 0
        for block in docpages.blocks(self.text):
            if block.file:
                path = self.folder / block.file
                self.assertTrue(path.parent.is_dir(), f"the page did not create {path.parent} before saving the file")
                path.write_text(block.text, encoding="utf-8")
            elif block.run == "default":
                for command, expected in docpages.commands(block):
                    code, output = run(command, self.folder, bin_dir)
                    with self.subTest(command=command):
                        self.assertEqual(output, expected)
                        self.assertEqual(code != 0, output.startswith("error:"))
                    steps += 1
        self.assertGreaterEqual(steps, 7)
        code, output = run(".venv/bin/cogl validate minha-ontologia", self.folder, bin_dir)
        self.assertEqual((code, output), (0, "ok: 2 types, 1 relationships, 0 pattern(s), 0 adapter(s)"))


if __name__ == "__main__":
    unittest.main()
