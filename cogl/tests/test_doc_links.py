"""The documentation links the language server shows lead to entries of the site.

The server links a keyword to <docs_url>/reference/<kind>/#<keyword>. MkDocs
serves reference/<kind>.md at reference/<kind>/, so each keyword needs an
explicit anchor equal to its name on that page.
"""
import re
import unittest
from pathlib import Path
from urllib.parse import urlparse

import yaml

from cogl.lsp.analysis import keyword_link

PACKAGE = Path(__file__).resolve().parent.parent
REFERENCE = PACKAGE / "docs" / "reference"
KEYWORDS = yaml.safe_load((PACKAGE / "src" / "cogl" / "grammar" / "keywords.yaml").read_text(encoding="utf-8"))


class DocLinks(unittest.TestCase):
    def test_every_keyword_link_has_its_anchor(self):
        missing = []
        for kind, words in KEYWORDS.items():
            page = (REFERENCE / f"{kind}.md").read_text(encoding="utf-8")
            anchors = set(re.findall(r"\{ *#([A-Za-z0-9_-]+) *\}", page))
            for word in words:
                url = urlparse(keyword_link("http://127.0.0.1:8000", kind, word))
                page_path = url.path.strip("/")
                self.assertEqual(page_path, f"reference/{kind}")
                if url.fragment not in anchors:
                    missing.append(f"{kind}#{url.fragment}")
        self.assertEqual(missing, [])


if __name__ == "__main__":
    unittest.main()
