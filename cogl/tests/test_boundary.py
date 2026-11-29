"""The cogl package does not depend on the project that uses it."""
import ast
import unittest
from pathlib import Path

PACKAGE = Path(__file__).resolve().parent.parent / "src" / "cogl"
PROJECT_PACKAGES = {"context", "discovery", "synthetic", "ontology", "tests"}


class Boundary(unittest.TestCase):
    def test_no_module_imports_the_project(self):
        found = []
        for path in sorted(PACKAGE.rglob("*.py")):
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                names = []
                if isinstance(node, ast.Import):
                    names = [a.name for a in node.names]
                elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                    names = [node.module]
                for name in names:
                    if name.split(".")[0] in PROJECT_PACKAGES:
                        found.append(f"{path.relative_to(PACKAGE)}:{node.lineno}: {name}")
        self.assertEqual(found, [])

    def test_grammars_ship_with_the_package(self):
        for kind in ("ontology", "adapter", "pattern"):
            self.assertTrue((PACKAGE / "grammar" / f"{kind}.schema.yaml").exists(), kind)
        self.assertFalse((PACKAGE / "grammar" / "proposal.schema.yaml").exists())


if __name__ == "__main__":
    unittest.main()
