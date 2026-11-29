"""Checks that a READ session of the official neo4j driver refuses writes and honours a timeout.

The free Cypher endpoint of the portal (design P4) depends on this: Neo4j community
has a single account with full access, so the transaction mode is the only guard.

Usage:
  .venv/bin/python -m portal.checks.neo4j_read_only
"""
import sys
import time

import neo4j
from neo4j.exceptions import ClientError, Neo4jError

from context.stores import config

URI = "bolt://127.0.0.1:7687"
MARK = "PortalReadOnlyCheck"
WRITES = {
    "CREATE": f"CREATE (n:{MARK} {{at: timestamp()}}) RETURN n",
    "MERGE": f"MERGE (n:{MARK} {{key: 'merge'}}) RETURN n",
    "SET": "MATCH (n:Entity) WITH n LIMIT 1 SET n.portal_check = true RETURN n",
    "DELETE": f"MATCH (n:{MARK}) DELETE n",
    "REMOVE": "MATCH (n:Entity) WITH n LIMIT 1 REMOVE n.name RETURN n",
    "CALL (write procedure)": f"CALL db.createLabel('{MARK}')",
}
LONG_QUERY = "UNWIND range(1, 2000000000) AS x WITH x WHERE x % 7 = 0 RETURN count(x)"


def driver():
    c = config()
    return neo4j.GraphDatabase.driver(URI, auth=(c.get("NEO4J_USER", "neo4j"), c["NEO4J_PASSWORD"]),
                                      notifications_min_severity="OFF")


def snapshot(d):
    with d.session(default_access_mode=neo4j.READ_ACCESS) as s:
        r = s.run("MATCH (n) WITH count(n) AS nodes MATCH ()-[r]->() RETURN nodes, count(r) AS edges").single()
        marks = s.run(f"MATCH (n:{MARK}) RETURN count(n) AS n").single()["n"]
        flagged = s.run("MATCH (n) WHERE n.portal_check IS NOT NULL RETURN count(n) AS n").single()["n"]
        return {"nodes": r["nodes"], "edges": r["edges"], "marks": marks, "flagged": flagged}


def try_write(d, query):
    with d.session(default_access_mode=neo4j.READ_ACCESS) as s:
        try:
            s.execute_read(lambda tx: list(tx.run(query)))
        except Neo4jError as error:
            return error.code
    return None


def try_timeout(d, seconds=1.0):
    @neo4j.unit_of_work(timeout=seconds)
    def work(tx):
        return list(tx.run(LONG_QUERY))

    start = time.monotonic()
    with d.session(default_access_mode=neo4j.READ_ACCESS) as s:
        try:
            s.execute_read(work)
            code = None
        except ClientError as error:
            code = error.code
    return code, time.monotonic() - start


def main():
    d = driver()
    ok = True
    print(f"neo4j driver {neo4j.__version__}")
    with d.session() as s:
        print("server", s.run("CALL dbms.components() YIELD name, versions, edition "
                              "RETURN name, versions[0] AS v, edition").single().values())
    before = snapshot(d)
    for clause, query in WRITES.items():
        code = try_write(d, query)
        refused = code is not None
        ok &= refused
        print(f"{clause:22} {'refused' if refused else 'ACCEPTED'}  {code or ''}")
    after = snapshot(d)
    unchanged = before == after
    ok &= unchanged
    print(f"graph unchanged: {unchanged} {after}")
    code, elapsed = try_timeout(d)
    stopped = code is not None and elapsed < 5
    ok &= stopped
    print(f"timeout 1s: {'stopped' if stopped else 'NOT STOPPED'} after {elapsed:.2f}s  {code or ''}")
    d.close()
    print("OK" if ok else "FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
