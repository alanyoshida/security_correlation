"""Prints the main numbers of a results file of measure.py."""
import json
import sys

for r in json.load(open(sys.argv[1])):
    load = r["load"]
    print(f"\n### x{r['copies']} findings x{r['findings_factor']}: neo4j {load['neo4j']} "
          f"es {sum(load['elasticsearch'].values())} docs, load {load['seconds']}s, consistent {load['consistent']}, "
          f"defects {load['defects']}")
    print(" investigation", r["investigation"])
    print(" mcp", {k: v for k, v in r["mcp_tools"].items() if k != "truncated"}, r["mcp_tools"]["truncated"])
    print(" portal", {k: (v["seconds"], v["status"]) for k, v in r["portal"].items()}, r["portal"]["defects"].get("summary"))
    f = r["facts"]
    print(" facts", {k: f[k] for k in ("findings_in_index", "expected", "target_right", "target_wrong", "without_target",
                                       "accuracy", "with_business_unit", "aggregation_seconds", "read_all_seconds")})
    d = r["discovery"]
    print(" discovery", d["seconds"], "s,", d["proposals"], d["by_kind"], d["measures"], "| peak RSS", r["peak_mb"], "MB")
