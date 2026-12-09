"""Scales the synthetic data set: N copies, each one another company of the same group.

Each copy k gets its own AWS accounts and organization, EC2 instance IDs, GCP projects
and folders, networks, scope names, GitHub organization, image digests and fact IDs; business
units and owners are shared (bu:pagamentos is the same BU in every copy). Copy 0
is the original, so the IP scenario and its answer key keep working.

--findings-factor F multiplies the findings of the raw sources inside each copy
(same targets, new IDs), for the facts test: many more facts per entity.

--flow-destinations N adds N network flows to each copy, from the same sources as the
original flows (taken in turn), each one to a distinct external destination in
198.18.0.0/15 with a port from a short list: the shape of real flow logs, where the
destinations are many. It measures how the CONNECTS_TO summary and the ExternalEndpoint
nodes grow (storage-split-check). Deterministic: no randomness.

The renaming is done on the serialized JSON of each file, keeping the case of each
match, because some sources carry IDs in upper case (source_x.hx_ref).

Usage, from the project root:
  .venv/bin/python experiments/volume/scale.py --copies 100 [--findings-factor 1] [--flow-destinations 0] --dest experiments/volume/data/x100
Then load it with:  .venv/bin/python -m context.load --source-dir experiments/volume/data/x100
"""
import argparse
import csv
import hashlib
import io
import json
import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "data" / "synthetic"

SCOPE_NAMES = ["plataforma-shared", "pagamentos-prod", "pagamentos-dev", "logistica-prod", "sandbox-legado",
               "org-sintetica-aws", "org-sintetica-gcp", "ou-nao-producao", "ou-producao", "pasta-dados"]
FACT_PREFIXES = ("ACH-SYNT-", "INC-SYNT-", "RSK-SYNT-", "flow-",  # flow-: the network flows (network-flows)
                 "ct-data-", "db-audit-")  # the data accesses (data-access-logs)


def same_case(match_text, replacement):
    return replacement.upper() if match_text.isupper() else replacement


def renamer(k):
    """The text substitutions of copy k (copy 0 changes nothing)."""
    if k == 0:
        return lambda text: text
    tag = f"c{k:04d}"
    rules = [
        # AWS account numbers and the management account.
        (re.compile(r"2222222222(\d\d)"), lambda m: f"2{k:09d}{m.group(1)}"),
        (re.compile(r"111111111111"), lambda m: f"1{k:09d}11"),
        (re.compile(r"o-synt000001", re.I), lambda m: same_case(m.group(0), f"o-synt{k:06d}")),
        (re.compile(r"ou-synt-(prod|naoprod)", re.I), lambda m: same_case(m.group(0), f"ou-synt-{m.group(1).lower()}-{tag}")),
        # GCP organization, folder and projects.
        (re.compile(r"(organizations|folders)/(9|8)00000000001", re.I),
         lambda m: f"{m.group(1)}/{m.group(2)}{k:011d}"),
        (re.compile(r"synt-(analytics-prod|ml-dev|orfao)", re.I),
         lambda m: same_case(m.group(0), f"synt-{m.group(1).lower()}-{tag}")),
        # Scope and network names (vpc-pagamentos-prod follows the scope name).
        (re.compile("|".join(re.escape(n) for n in SCOPE_NAMES), re.I),
         lambda m: same_case(m.group(0), f"{m.group(0).lower()}-{tag}")),
        (re.compile(r"org-sintetica(?![\w-]*-c\d{4})", re.I), lambda m: same_case(m.group(0), f"org-sintetica-{tag}")),
        # EC2 instance IDs are unique across AWS: a new one per copy. GCP instance names are
        # unique only inside a project and stay repeated, as in a real group of companies.
        (re.compile(r"\bi-([0-9a-f]{17})\b", re.I),
         lambda m: same_case(m.group(0), "i-" + hashlib.sha256(f"{m.group(1).lower()}/{k}".encode()).hexdigest()[:17])),
        # S3 bucket names are global and the ARN has no account: a new name per copy.
        (re.compile(r"arn:aws:s3:::([a-z0-9.-]+)", re.I), lambda m: f"arn:aws:s3:::{m.group(1)}-{tag}"),
        # Image digests.
        (re.compile(r"sha256:([0-9a-f]{64})"),
         lambda m: "sha256:" + hashlib.sha256(f"{m.group(1)}/{k}".encode()).hexdigest()),
        # Fact IDs.
        (re.compile("(" + "|".join(FACT_PREFIXES) + ")", re.I), lambda m: f"{m.group(1)}{tag}-"),
    ]

    def rename(text):
        for pattern, replacement in rules:
            text = pattern.sub(replacement, text)
        return text
    return rename


def multiply_findings(docs, factor):
    """factor copies of each raw finding, with new IDs (the first copy keeps the original)."""
    if factor <= 1:
        return docs
    out = []
    for doc in docs:
        text = json.dumps(doc, ensure_ascii=False)
        out.append(doc)
        for m in range(1, factor):
            out.append(json.loads(text.replace("ACH-SYNT-", f"ACH-SYNT-F{m:03d}-")))
    return out


PORTS = (443, 80, 53, 22, 8443)


def spread_flows(docs, n, k):
    """docs plus n flows of copy k, each to a distinct external destination (198.18.0.0/15)."""
    if n <= 0 or not docs:
        return docs
    extra = []
    for i in range(n):
        base = docs[i % len(docs)]
        flow = dict(base)
        flow.update(flow_id=f"flow-spread-c{k:04d}-{i:06d}", dst_ip=f"198.{18 + i // 65536}.{i // 256 % 256}.{i % 256}",
                    dst_port=PORTS[i % len(PORTS)], protocol="tcp")
        extra.append(flow)
    return docs + extra


def scale(copies, dest, findings_factor=1, source=SOURCE, flow_destinations=0):
    dest = Path(dest)
    if dest.exists():
        shutil.rmtree(dest)
    (dest / "raw").mkdir(parents=True)
    graph = json.loads((source / "graph.json").read_text(encoding="utf-8"))
    graph_text = json.dumps(graph, ensure_ascii=False)
    texts = {name: (source / f"{name}.json").read_text(encoding="utf-8") for name in ("incidents", "risks")}
    raw_texts = {p.stem: p.read_text(encoding="utf-8") for p in sorted((source / "raw").glob("*.json"))}
    spreadsheet_text = (source / "business_units.csv").read_text(encoding="utf-8")

    nodes, edges, seen_edges = {}, [], set()
    merged = {name: [] for name in texts}
    raw = {name: [] for name in raw_texts}
    rows, seen_rows = [], set()
    for k in range(copies):
        rename = renamer(k)
        g = json.loads(rename(graph_text))
        for n in g["nodes"]:
            nodes.setdefault(n["id"], n)
        for e in g["edges"]:
            key = (e["from"], e["relationship"], e["to"], json.dumps(e.get("props"), sort_keys=True))
            if key not in seen_edges:
                seen_edges.add(key)
                edges.append(e)
        for name, text in texts.items():
            merged[name].extend(json.loads(rename(text)))
        for name, text in raw_texts.items():
            docs = json.loads(rename(text))
            if name in ("snyk", "tenable_vm", "tenable_cs"):
                docs = multiply_findings(docs, findings_factor)
            if name == "vpc_flow":
                docs = spread_flows(docs, flow_destinations, k)
            raw[name].extend(docs)
        for row in csv.DictReader(io.StringIO(rename(spreadsheet_text))):
            key = tuple(row.values())
            if key not in seen_rows:
                seen_rows.add(key)
                rows.append(row)

    def write(path, content):
        path.write_text(json.dumps(content, ensure_ascii=False) + "\n", encoding="utf-8")

    write(dest / "graph.json", {"nodes": list(nodes.values()), "edges": edges})
    for name, docs in merged.items():
        write(dest / f"{name}.json", docs)
    for name, docs in raw.items():
        write(dest / "raw" / f"{name}.json", docs)
    with open(dest / "business_units.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    for name in ("scenario.json", "discovery_answer_key.json"):
        shutil.copy(source / name, dest / name)
    return {"copies": copies, "findings_factor": findings_factor, "flow_destinations": flow_destinations, "nodes": len(nodes), "edges": len(edges),
            "raw": {name: len(docs) for name, docs in raw.items()},
            "incidents": len(merged["incidents"]), "risks": len(merged["risks"]), "spreadsheet_rows": len(rows)}


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--copies", type=int, required=True)
    p.add_argument("--findings-factor", type=int, default=1)
    p.add_argument("--flow-destinations", type=int, default=0)
    p.add_argument("--dest", required=True)
    args = p.parse_args()
    print(json.dumps(scale(args.copies, args.dest, args.findings_factor, flow_destinations=args.flow_destinations),
                     indent=1))


if __name__ == "__main__":
    main()
