"""Completion and hover answer within 200 ms (95th percentile) on the example ontology."""
import time
import unittest
from pathlib import Path

from cogl.lsp import analysis
from cogl.lsp.context import word_at
from cogl.lsp.workspace import Workspace

ONTOLOGY = Path(__file__).resolve().parent / "data" / "example" / "ontology.yaml"
LIMIT = 0.200
CALLS = 50


def p95(durations):
    ordered = sorted(durations)
    return ordered[max(int(round(0.95 * len(ordered))) - 1, 0)]


class Performance(unittest.TestCase):
    def setUp(self):
        self.text = ONTOLOGY.read_text(encoding="utf-8")
        self.lines = self.text.split("\n")
        self.ws = Workspace()
        self.ws.set_text(ONTOLOGY, self.text)   # an open file: the first call also builds the model
        content = [n for n, line in enumerate(self.lines) if line.strip() and not line.lstrip().startswith("#")]
        step = max(len(content) // CALLS, 1)
        self.positions = content[::step][:CALLS]
        self.assertEqual(len(self.positions), CALLS)

    def measure(self, call):
        durations = []
        for number in self.positions:
            start = time.perf_counter()
            call(number)
            durations.append(time.perf_counter() - start)
        return durations

    def test_completion(self):
        durations = self.measure(lambda n: analysis.completions(ONTOLOGY, n, len(self.lines[n]), self.ws))
        print(f"\ncompletion p95: {p95(durations) * 1000:.1f} ms", end=" ")
        self.assertLess(p95(durations), LIMIT)

    def test_hover(self):
        def hover(number):
            line = self.lines[number]
            words = [m for m in range(len(line)) if word_at(self.text, number, m)]
            analysis.hover(ONTOLOGY, number, words[-1] if words else 0, self.ws)
        durations = self.measure(hover)
        print(f"\nhover p95: {p95(durations) * 1000:.1f} ms", end=" ")
        self.assertLess(p95(durations), LIMIT)

    def test_diagnostics_after_a_change(self):
        durations = []
        for i in range(10):
            self.ws.set_text(ONTOLOGY, self.text.replace("version: 0.2.0", f"version: 0.2.{i + 1}"))
            start = time.perf_counter()
            analysis.diagnostics(ONTOLOGY, self.ws)
            durations.append(time.perf_counter() - start)
        print(f"\ndiagnostics p95: {p95(durations) * 1000:.1f} ms", end=" ")
        self.assertLess(p95(durations), LIMIT)


if __name__ == "__main__":
    unittest.main()
