"""Records the Anthropic API responses of the Cypher assistant for the replay tests (cypher-assistant 4.1).

    .venv/bin/python -m tests.record_cypher_assistant            # every case
    .venv/bin/python -m tests.record_cypher_assistant outside    # the cases whose name has "outside"

Needs ANTHROPIC_API_KEY (in .env or the environment) and runs only over the synthetic data: the
question and the ontology guide go to the Anthropic API. Each case is written to
tests/data/cypher_assistant/<case>.json with the responses in order and the ontology names the
delivered query uses, so that the replay test can say when a recording went stale.
"""
import json
import sys
from pathlib import Path

DIR = Path(__file__).resolve().parent / "data" / "cypher_assistant"

SYNTAX_ERROR = ("Invalid input 'RETURN': expected ')' or 'WHERE' (line 1, column 68 (offset: 67))\n"
                "\"MATCH (w:Workload)-[:RUNS_ON]->(c:Cluster {name: 'eks-pagamentos'} RETURN w.name\"")

# The recorded cases: question, previous (a refinement) or None.
CASES = {
    "graph_question": {"question": "Quais workloads rodam no cluster eks-pagamentos?", "previous": None},
    "outside_graph": {"question": "Quais achados afetam o api-checkout?", "previous": None},
    "refine_syntax_error": {
        "question": "Quais workloads rodam no cluster eks-pagamentos?",
        "previous": {"query": "MATCH (w:Workload)-[:RUNS_ON]->(c:Cluster {name: 'eks-pagamentos'} RETURN w.name",
                     "error": SYNTAX_ERROR}},
    "mixed_question": {"question": "Quais workloads do escopo pagamentos-prod têm achados críticos abertos?",
                       "previous": None},
}


class RecordingClient:
    """The real client, keeping every response as a plain dict."""

    def __init__(self, client):
        from types import SimpleNamespace
        self.client, self.responses = client, []
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self.create))

    def create(self, **kwargs):
        response = self.client.beta.messages.create(**kwargs)
        self.responses.append({
            "stop_reason": response.stop_reason, "model": response.model,
            "content": [b.to_dict() for b in response.content],
            "usage": {k: v for k, v in response.usage.to_dict().items() if isinstance(v, (int, float, str))}})
        return response


def record(name, case, settings):
    from ontology import validate
    from portal.api import agent, cypher_assistant
    client = RecordingClient(agent.default_client(settings["key"]))
    out = cypher_assistant.assist_work(client, settings["model"], validate.ROOT, case["question"], case["previous"])
    DIR.mkdir(parents=True, exist_ok=True)
    doc = {"case": name, **case, "model": settings["model"], "responses": client.responses,
           "recorded": {k: out[k] for k in ("status", "query", "types", "relationships", "stop")}}
    (DIR / f"{name}.json").write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n")
    return out


def main(argv):
    from portal.api import agent
    settings = agent.settings()
    if not settings["enabled"]:
        print(f"not recording: {settings['reason']}")
        return 1
    for name, case in CASES.items():
        if argv and not any(a in name for a in argv):
            continue
        out = record(name, case, settings)
        print(f"{name}: {out['status']} ({out['stop']}, {out['rounds']} rounds) {out['query']!r}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
