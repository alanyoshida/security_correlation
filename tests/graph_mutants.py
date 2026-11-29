"""Defects planted in a graph, to measure the graph verifier (context/verify.py).

Port of experiments/semantic-standards/mutantes.py to the English data format.
Each class D01-D18 plants one defect per mutant, in a randomly chosen place with
a fixed seed. Classes N1-N4 are valid changes that must not be reported.

Graph format: {"nodes": [{"id", "type", "props"}], "edges": [{"from", "relationship", "to", "props"}]}.
"""
import copy
import random
from datetime import datetime, timedelta

SEED = 42
PER_CLASS = 10
FMT = "%Y-%m-%dT%H:%M:%SZ"
DEFECTS = [f"D{i:02d}" for i in range(1, 19)]
CONTROLS = ["N1", "N2", "N3", "N4"]


def _plus(date, **delta):
    return (datetime.strptime(date, FMT) + timedelta(**delta)).strftime(FMT)


class Factory:
    def __init__(self, graph, model):
        self.g, self.m = graph, model

    def _copy(self):
        return copy.deepcopy(self.g)

    def _with_edge(self, edge):
        g = self._copy()
        g["edges"].append(copy.deepcopy(edge))
        return g

    def _edit_edge(self, i, fn):
        g = self._copy()
        fn(g["edges"][i]["props"])
        return g

    def _edit_node(self, i, fn):
        g = self._copy()
        fn(g["nodes"][i])
        return g

    # Address edges stay out of the "new edge" mutations, so the planted defect
    # does not also create an address overlap (D18).
    def _edges(self, without_address=True, without_end=False):
        return [(i, e) for i, e in enumerate(self.g["edges"])
                if not (without_address and e["relationship"] == "HAS_ADDRESS")
                and not (without_end and e["props"].get("until"))]

    def _accepts(self, side, type_):
        return self.m.accepts(side, type_)

    # --- defects -------------------------------------------------------------
    def D01(self):
        return [lambda i=i: self._edit_node(i, lambda n: n.update(type="NoSuchType")) for i in range(len(self.g["nodes"]))]

    def D02(self):
        out = []
        for i, n in enumerate(self.g["nodes"]):
            parent = self.m.types[n["type"]].parent
            # Workload and Cluster stay out: RUNS_ON requires the exact type, and the
            # change would plant a second defect (wrong relationship end).
            if parent and self.m.types[parent].abstract and n["type"] not in ("Workload", "Cluster"):
                out.append(lambda i=i, parent=parent: self._edit_node(i, lambda n: n.update(type=parent)))
        return out

    def _wrong_end(self, side):
        out = []
        for _, e in self._edges():
            rel = self.m.relationships[e["relationship"]]
            allowed = rel.sources if side == "from" else rel.targets
            for n in self.g["nodes"]:
                if not self._accepts(allowed, n["type"]) and n["type"] != "NetworkAddress":
                    out.append(lambda e=e, n=n: self._with_edge({**e, side: n["id"]}))
                    break
        return out

    def D03(self):
        return self._wrong_end("from")

    def D04(self):
        return self._wrong_end("to")

    def D05(self):
        return [lambda e=e: self._with_edge({**e, "relationship": "NO_SUCH_RELATIONSHIP"}) for _, e in self._edges()]

    def D06(self):
        return [lambda i=i: self._edit_edge(i, lambda p: p.pop("source")) for i, _ in self._edges(False)]

    def D07(self):
        return [lambda i=i: self._edit_edge(i, lambda p: p.pop("since")) for i, _ in self._edges(False, True)]

    def D08(self):
        return [lambda i=i, e=e: self._edit_edge(i, lambda p: p.update(until=_plus(e["props"]["since"], days=-1)))
                for i, e in self._edges(True, True)]

    def D09(self):
        return [lambda i=i: self._edit_edge(i, lambda p: p.update(since="yesterday")) for i, _ in self._edges(True, True)]

    def D10(self):
        return [lambda e=e: self._with_edge({**e, "to": "id:does-not-exist"}) for _, e in self._edges()]

    def D11(self):
        out = []
        for i, n in enumerate(self.g["nodes"]):
            if n["type"] == "Image":
                out.append(lambda i=i: self._edit_node(i, lambda n: n["props"].pop("digest")))
            elif n["type"] == "NetworkAddress":
                out.append(lambda i=i: self._edit_node(i, lambda n: n["props"].pop("network")))
        return out

    def D12(self):
        images = [(i, n) for i, n in enumerate(self.g["nodes"]) if n["type"] == "Image"]
        return [lambda i=i, o=o: self._edit_node(i, lambda n: n["props"].update(digest=o["props"]["digest"]))
                for i, _ in images for _, o in images if o is not self.g["nodes"][i]]

    def D13(self):
        return [lambda i=i: self._edit_edge(i, lambda p: p.update(source="inferred")) for i, _ in self._edges(False)]

    def D14(self):
        return [lambda i=i, v=v: self._edit_edge(i, lambda p: p.update(source="inferred", confidence=v))
                for k, (i, _) in enumerate(self._edges(False)) for v in ([1.7] if k % 2 else [-0.2])]

    def D15(self):
        resources = [n["id"] for n in self.g["nodes"] if self._accepts(["Resource"], n["type"])]
        return [lambda a=a, b=b: self._with_edge(
            {"from": a, "relationship": "AFFECTS", "to": b, "props": {"source": "synthetic", "since": "2026-01-01T00:00:00Z"}})
            for a, b in zip(resources, resources[1:])]

    def D16(self):
        out = [lambda i=i: self._edit_node(i, lambda n: n["props"].update(level="region"))
               for i, n in enumerate(self.g["nodes"]) if n["type"] == "Scope"]
        out += [lambda i=i: self._edit_edge(i, lambda p: p.update(level="total"))
                for i, e in enumerate(self.g["edges"]) if e["relationship"] == "ACCESSES"]
        return out

    def D17(self):
        def without(i):
            g = self._copy()
            del g["edges"][i]
            return g
        resources = {n["id"] for n in self.g["nodes"] if self._accepts(["Resource"], n["type"])}
        return [lambda i=i: without(i) for i, e in enumerate(self.g["edges"])
                if e["relationship"] == "LOCATED_IN" and e["from"] in resources]

    def D18(self):
        out = []
        resources = sorted({e["from"] for e in self.g["edges"] if e["relationship"] == "HAS_ADDRESS"})
        for e in self.g["edges"]:
            if e["relationship"] == "HAS_ADDRESS":
                other = next(r for r in resources if r != e["from"])
                out.append(lambda e=e, other=other: self._with_edge({**e, "from": other}))
        return out

    # --- controls: valid changes --------------------------------------------------
    def N1(self):
        used = {(e["from"], e["to"]) for e in self.g["edges"] if e["relationship"] == "USES_IDENTITY"}
        compute = [n["id"] for n in self.g["nodes"] if self._accepts(["Compute"], n["type"])]
        identities = [n["id"] for n in self.g["nodes"] if n["type"] == "WorkloadIdentity"]
        return [lambda c=c, i=i: self._with_edge(
            {"from": c, "relationship": "USES_IDENTITY", "to": i,
             "props": {"source": "synthetic", "since": "2026-01-01T00:00:00Z"}})
            for c in compute for i in identities if (c, i) not in used]

    def N2(self):
        # Closing an edge of a relationship with required_from can leave a node
        # without a current edge, which is a real defect (D17), not a valid change.
        required = {r.name for r in self.m.relationships.values() if r.required_from}
        return [lambda i=i, e=e: self._edit_edge(i, lambda p: p.update(until=_plus(e["props"]["since"], days=30)))
                for i, e in self._edges(True, True) if e["relationship"] not in required]

    def N3(self):
        open_ = {e["to"] for e in self.g["edges"] if e["relationship"] == "HAS_ADDRESS" and not e["props"].get("until")}
        return [lambda e=e: self._with_edge(
            {**e, "props": {**e["props"], "since": "2027-06-01T00:00:00Z", "until": "2027-06-02T00:00:00Z"}})
            for e in self.g["edges"] if e["relationship"] == "HAS_ADDRESS" and e["to"] not in open_]

    def N4(self):
        return [lambda i=i: self._edit_edge(i, lambda p: p.update(source="inferred", confidence=0.8))
                for i, _ in self._edges(False)]


def generate(graph, model, per_class=PER_CLASS):
    """[(class, number, mutated graph)] in a fixed order, drawn with a fixed seed. N0 is the original."""
    factory = Factory(graph, model)
    out = [("N0", 0, graph)]
    for name in CONTROLS + DEFECTS:
        candidates = getattr(factory, name)()
        rng = random.Random(f"{SEED}-{name}")
        chosen = rng.sample(candidates, min(per_class, len(candidates)))
        out += [(name, k, fn()) for k, fn in enumerate(chosen)]
    return out
