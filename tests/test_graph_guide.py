"""The guide "Conferir e comparar um grafo" (cogl/docs/guides/verify-graph.md) works as written.

Runs the commands of the blocks marked to run, in order, from the project root,
with the work files of the guide (data/...) in a temporary folder, and compares
what they print with what the guide shows. The ontology change of the guide is
merged into the copy of the ontology where the guide tells the reader to edit it.

Needs the local Neo4j loaded with the synthetic data; skipped otherwise.
"""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

from cogl import docpages, language
from context.stores import Graph, StoreError

ROOT = Path(__file__).resolve().parent.parent
GUIDE = ROOT / "cogl" / "docs" / "guides" / "verify-graph.md"


class GraphGuide(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            count = Graph().cypher("MATCH (n:Entity) RETURN count(n) AS n")[0]["n"]
        except (StoreError, OSError) as error:
            raise unittest.SkipTest(f"Neo4j not available: {error}")
        if not count:
            raise unittest.SkipTest("empty graph; run python3 -m context.load")

    def run_command(self, command, work):
        command = command.replace(".venv/bin/", f"{Path(sys.executable).parent}/").replace("data/", f"{work}/")
        result = subprocess.run(["bash", "-c", command], cwd=ROOT, capture_output=True, text=True,
                                env={**os.environ, "PYTHONPATH": str(ROOT)})
        return result.returncode, (result.stdout + result.stderr).strip("\n").replace(f"{work}/", "data/")

    def test_commands_print_what_the_guide_shows(self):
        text = GUIDE.read_text(encoding="utf-8")
        ran = []
        with tempfile.TemporaryDirectory() as work:
            for block in docpages.blocks(text):
                if block.check == "ontology":
                    path = Path(work) / "ontology-next" / "ontology.yaml"
                    data = language.load_yaml(path.read_text(encoding="utf-8"))
                    merged = docpages.merge(data, language.load_yaml(block.text))
                    path.write_text(yaml.safe_dump(merged, allow_unicode=True, sort_keys=False), encoding="utf-8")
                elif block.run == "default":
                    for command, expected in docpages.commands(block):
                        code, output = self.run_command(command, work)
                        with self.subTest(command=command):
                            self.assertEqual(output, expected)
                        ran.append(code)
        self.assertEqual(ran, [0, 0, 0, 0, 1, 1, 0, 0], "exit codes of the commands, in order")

    def test_guide_explains_every_defect_class(self):
        from cogl.verify import DEFECT_CLASSES
        text = GUIDE.read_text(encoding="utf-8")
        for code in DEFECT_CLASSES:
            with self.subTest(code=code):
                self.assertRegex(text, rf"\n\| {code} \| [^|]+ \| [^|]+ \| [^|]+ \|\n")


if __name__ == "__main__":
    unittest.main()
