"""End-to-end walkthrough of the portal in a browser, on a sandbox copy of the project (task 8.2).

The portal works on the repository it runs in, so trialing, saving cases, judging and
approving from the screen would commit to the project. This walkthrough points the API
at the discovery evaluation copy (USES_IDENTITY and a Snyk mapping removed, see
discovery/evaluate.py), loads the stores from that copy, and drives the screens with the
three test users:

  1. tester    runs the IP scenario and saves it as a case
  2. tester    puts the proposal that recreates USES_IDENTITY under trial
  3. tester    sees the trial edges in the graph
  4. tester    runs the case with the proposal, compares and judges it
  5. approver  sees that the new relationship needs its name, then approves it
  6. reader    runs the investigation without proposal: identity and reach are back
  7. both      the two mappings and the new relationship of source_x: trial, cases, approval,
               and the new CONNECTS_TO edges in the graph through the Cypher screen
  8. tester    saves a second case and edits the T1071 pattern, saved as a proposal
  9. tester    trials the edit and runs the cases with it: one fails with the proposal
 10. approver  is refused without justification, then approves the edit with one

Then it checks the commits in the copy and the audit records, and restores the normal
load of the stores. Needs: the stores, keycloak and its test users, the portal-web dev
server on 5173, and port 8010 free (stop the portal-api launch configuration first).

Usage:
  .venv/bin/python -m portal.checks.walkthrough [--shots DIR]
"""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
WEB = "http://127.0.0.1:5173"
API = "http://127.0.0.1:8010"


def log(step, message):
    print(f"[{step}] {message}", flush=True)


def wait_health(timeout=60):
    end = time.time() + timeout
    while time.time() < end:
        try:
            with urllib.request.urlopen(f"{API}/api/health", timeout=2):
                return
        except OSError:
            time.sleep(0.5)
    raise RuntimeError("the sandbox API did not start")


class Walk:
    def __init__(self, browser, passwords, shots, workspace, scenario):
        self.browser, self.passwords, self.shots = browser, passwords, shots
        self.workspace, self.scenario = workspace, scenario
        self.notes = []
        self.pages = []

    def failure_shots(self):
        for i, page in enumerate(self.pages):
            if not page.is_closed() and self.shots:
                page.screenshot(path=os.path.join(self.shots, f"walk-failure-{i}.png"), full_page=True)
                log("failure", f"page {i}: {page.url} :: {page.inner_text('main')[:300]!r}")

    def page(self, role):
        context = self.browser.new_context(viewport={"width": 1400, "height": 1000})
        page = context.new_page()
        page.goto(f"{WEB}/")
        page.wait_for_selector("#username", timeout=20000)
        page.fill("#username", role)
        page.fill("#password", self.passwords[role])
        page.click("#kc-login")
        page.wait_for_selector("[data-testid=who]", timeout=20000)
        self.pages.append(page)
        return page

    def shot(self, page, name):
        if self.shots:
            page.screenshot(path=os.path.join(self.shots, f"walk-{name}.png"), full_page=True)

    def check(self, condition, message):
        if not condition:
            raise AssertionError(message)
        self.notes.append(message)

    def open_proposal(self, page, text):
        page.goto(f"{WEB}/#proposals")
        page.locator("[data-testid=proposal-list] tbody tr", has_text=text).first.click()
        page.wait_for_selector("[data-testid=proposal-detail]")

    def run(self):
        e = self.scenario["expected"]
        tester = self.page("tester")

        # 1. case from the traversal
        tester.goto(f"{WEB}/#traversal")
        tester.click("[data-testid=run-traversal]")
        tester.wait_for_selector("[data-testid=hops]")
        hops = tester.locator("[data-testid=hops] button").all_inner_texts()
        self.check("9. identity (0)" in hops, "1. sem USES_IDENTITY, o salto identity da cópia vem vazio")
        tester.locator("label", has_text="Título").locator("input").fill("Cenário do IP (sandbox)")
        tester.click("[data-testid=save-case]")
        tester.wait_for_selector("text=/Caso case-[0-9a-f]{10} salvo/")
        self.check(True, "1. o testador salvou o cenário do IP como caso, com commit")
        self.shot(tester, "1-case")

        # 2. trial of the proposal that recreates USES_IDENTITY
        self.open_proposal(tester, "compute_inventory")
        inv = tester.locator("[data-testid=proposal-detail] h2").inner_text()
        tester.fill("[data-testid=relationship-name]", "USES_IDENTITY")
        tester.click("text=Pôr em teste")
        tester.wait_for_selector("text=trial: ok", timeout=120000)
        self.check(True, f"2. o testador pôs {inv} em teste pelo portal")

        # 3. trial edges in the graph
        tester.goto(f"{WEB}/#graph")
        tester.select_option("[data-testid=trial-picker]", inv)
        tester.fill("[data-testid=entity-query]", "api-checkout")
        tester.click("text=Buscar")
        tester.locator("tr.clickable", has_text="222222222201:cluster/eks-pagamentos/").first.click()
        tester.wait_for_selector("text=vizinhos de")
        options = tester.locator("label", has_text="Relação").locator("select").inner_text()
        self.check("USES_IDENTITY" in options, "3. com a proposta escolhida, a vizinhança mostra a aresta USES_IDENTITY em teste")
        self.shot(tester, "3-graph-trial")

        # 4. case with the proposal, comparison and judgment
        tester.goto(f"{WEB}/#cases")
        tester.select_option("[data-testid=trial-picker]", inv)
        tester.locator("[data-testid=cases] button", has_text="Rodar").first.click()
        tester.wait_for_selector("[data-testid=comparison]", timeout=60000)
        table = tester.inner_text("[data-testid=comparison]")
        self.check(f"+ {e['identity']}" in table, "4. a comparação mostra a identidade entrando com a proposta")
        self.check("passou" in tester.inner_text("main"), "4. o caso passa com a proposta")
        tester.locator("input[placeholder=Comentário]").fill("a identidade e o alcance batem com o gabarito")
        tester.click("text=Registrar julgamento")
        tester.wait_for_selector("text=Julgamento gravado")
        self.check(True, "4. o testador registrou o julgamento \"faz sentido\" na proposta")
        self.shot(tester, "4-comparison")
        tester.context.close()

        # 5. approval of the relationship, which needs its final name
        approver = self.page("approver")
        self.open_proposal(approver, inv)
        self.check(approver.locator("[data-testid=approve]").is_disabled(),
                   "5. sem o nome final, o botão de aprovar a relação nova fica desligado")
        approver.fill("[data-testid=relationship-name]", "USES_IDENTITY")
        approver.click("[data-testid=approve]")
        approver.wait_for_selector("text=/approve: ok · commit [0-9a-f]{10}/", timeout=180000)
        self.check(self.workspace.locate(inv)[0] == "approved", f"5. o aprovador aprovou {inv} pelo portal")
        self.shot(approver, "5-approved")
        approver.context.close()

        # 6. the investigation without proposal sees the relationship
        reader = self.page("reader")
        reader.goto(f"{WEB}/#traversal")
        reader.click("[data-testid=run-traversal]")
        reader.wait_for_selector("[data-testid=hops]")
        hops = reader.locator("[data-testid=hops] button").all_inner_texts()
        self.check("9. identity (1)" in hops, "6. sem proposta, a investigação volta a encontrar a identidade")
        self.check(f"11. reach ({len(e['reach'])})" in hops, "6. e o alcance do gabarito")
        reader.context.close()

        # 7. the new source: its two mappings and then the new relationship, each trialed, tested and approved
        pending = self.workspace.all_in("pending")
        maps = sorted(p["id"] for p in pending if p["source"] == "source_x" and p["kind"] == "mapping")
        rel = next(p["id"] for p in pending if p["source"] == "source_x" and p["kind"] == "new_relationship")
        for pid in [*maps, rel]:
            tester = self.page("tester")
            self.open_proposal(tester, pid)
            if pid == rel:
                tester.fill("[data-testid=relationship-name]", "CONNECTS_TO")
            tester.click("text=Pôr em teste")
            tester.wait_for_selector("text=trial: ok", timeout=120000)
            tester.goto(f"{WEB}/#cases")
            tester.select_option("[data-testid=trial-picker]", pid)
            tester.click("text=Rodar todos")
            tester.wait_for_selector("button:has-text('Rodar todos…')", timeout=10000)
            tester.wait_for_selector("button:has-text('Rodar todos…')", state="detached", timeout=180000)
            tester.context.close()
            approver = self.page("approver")
            self.open_proposal(approver, pid)
            if pid == rel:
                approver.fill("[data-testid=relationship-name]", "CONNECTS_TO")
            approver.click("[data-testid=approve]")
            approver.wait_for_selector("text=/approve: ok · commit [0-9a-f]{10}/", timeout=180000)
            approver.context.close()
            self.check(self.workspace.locate(pid)[0] == "approved", f"7. {pid} da source_x posto em teste, testado e aprovado")
        tester = self.page("tester")
        tester.goto(f"{WEB}/#cypher")
        tester.fill("[data-testid=cypher-query]",
                    "MATCH (c:Compute)-[r:CONNECTS_TO]->(d:Database) RETURN c.name AS compute, d.name AS database")
        tester.click("[data-testid=run-cypher]")
        tester.wait_for_selector("text=linha(s) em")
        text = tester.inner_text("main")
        self.check("db-pagamentos" in text and "0 linha(s)" not in text,
                   "7. a relação nova CONNECTS_TO aparece no grafo, sem proposta, pela consulta Cypher")
        self.shot(tester, "7-connects-to")
        tester.context.close()
        # 8. a second case, now with identity and reach, and an edit of the pattern that drops the reach hop
        tester = self.page("tester")
        tester.goto(f"{WEB}/#traversal")
        tester.locator("label", has_text="Horário").locator("input").fill(self.scenario["at"].replace(":12:", ":13:"))
        tester.click("[data-testid=run-traversal]")
        tester.wait_for_selector("[data-testid=hops]")
        tester.locator("label", has_text="Título").locator("input").fill("Cenário do IP com alcance (sandbox)")
        tester.click("[data-testid=save-case]")
        tester.wait_for_selector("text=/Caso case-[0-9a-f]{10} salvo/")
        self.check(True, "8. o testador salvou um segundo caso, já com identidade e alcance")
        tester.goto(f"{WEB}/#editor")
        tester.wait_for_selector("text=servidor de linguagem conectado", timeout=120000)
        tester.click("text=patterns/T1071.yaml")
        pattern = yaml.safe_load((self.workspace.ontology / "patterns" / "T1071.yaml").read_text(encoding="utf-8"))
        pattern["hops"] = [h for h in pattern["hops"] if h["id"] != "reach"]
        pattern["facts"] = [f for f in pattern["facts"] if f["target"] != "reach"]
        edited = yaml.safe_dump(pattern, allow_unicode=True, sort_keys=False)
        tester.evaluate("text => window.__coglEditor.getModel().setValue(text)", edited)
        tester.wait_for_timeout(2000)
        self.check(re.search(r"(^|\s)0 erro\(s\)", tester.inner_text("main")) is not None,
                   "8. o padrão editado não tem erro no editor")
        tester.fill("[data-testid=edit-summary]", "T1071 sem o salto de alcance")
        tester.click("[data-testid=save-edit]")
        tester.wait_for_selector("text=/Proposta edt-[0-9a-f]{10} criada/", timeout=60000)
        edt = tester.locator("main .ok a").inner_text()
        self.check(edt.startswith("edt-"), f"8. o testador salvou a edição do padrão como a proposta {edt}")
        self.shot(tester, "8-editor")

        # 9. the edit under trial makes the second case fail
        self.open_proposal(tester, edt)
        tester.click("text=Pôr em teste")
        tester.wait_for_selector("text=trial: ok", timeout=60000)
        tester.goto(f"{WEB}/#cases")
        tester.select_option("[data-testid=trial-picker]", edt)
        tester.click("text=Rodar todos")
        tester.wait_for_selector("text=falhou com a proposta", timeout=120000)
        self.check(True, "9. com a edição em teste, o caso com alcance falha com a proposta")
        self.shot(tester, "9-failing")
        tester.context.close()

        # 10. approval of the edit: refused without justification, accepted with one
        approver = self.page("approver")
        self.open_proposal(approver, edt)
        approver.click("[data-testid=approve]")
        approver.wait_for_selector("[role=alert]")
        self.check("needs a justification" in approver.inner_text("[role=alert]"),
                   "10. aprovar a edição com caso falhando e sem justificativa é recusado")
        self.check(self.workspace.locate(edt)[0] == "pending", "10. a edição continua pendente")
        self.shot(approver, "10-refused")
        approver.fill("[data-testid=justification]", "o alcance passa a ser investigado pelo padrão T1078.004")
        approver.click("[data-testid=approve]")
        approver.wait_for_selector("text=/approve: ok · commit [0-9a-f]{10}/", timeout=120000)
        self.check(self.workspace.locate(edt)[0] == "approved", "10. com justificativa, a edição é aprovada")
        approver.goto(f"{WEB}/#ontology")
        approver.wait_for_selector("[data-testid=history]")
        history = approver.inner_text("[data-testid=history]")
        self.check(inv in history and edt in history, "10. o histórico de versões mostra as aprovações")
        self.shot(approver, "10-history")
        approver.context.close()

        return inv, edt


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--shots", help="folder for the screenshots")
    args = parser.parse_args(argv)
    from playwright.sync_api import sync_playwright

    from context.load import load
    from context.stores import Facts, Graph, config
    from discovery.discover import discover
    from discovery.evaluate import prepare_copy
    from portal.api.audit import Audit

    source = ROOT / "data" / "synthetic"
    graph, facts = Graph(), Facts()
    answer_key = json.loads((source / "discovery_answer_key.json").read_text(encoding="utf-8"))
    scenario = json.loads((source / "scenario.json").read_text(encoding="utf-8"))
    passwords = {r: config()[f"PORTAL_{r.upper()}_PASSWORD"] for r in ("reader", "tester", "approver")}
    if args.shots:
        os.makedirs(args.shots, exist_ok=True)
    started = time.time()
    tmp = tempfile.TemporaryDirectory(prefix="portal-walk-")
    server = None
    try:
        workspace = prepare_copy(Path(tmp.name) / "workspace", answer_key)
        log("setup", f"sandbox copy at {workspace.root}")
        assert load(source, graph, facts, workspace.ontology)["consistent"]
        _, generated = discover(workspace, graph, facts)
        log("setup", f"stores loaded from the copy; {len(generated)} proposals discovered")
        tests_index = f"portal-tests-walk-{os.getpid()}"
        env = {**os.environ, "PORTAL_WORKSPACE": str(workspace.root), "PORTAL_TESTS_INDEX": tests_index}
        server = subprocess.Popen([str(ROOT / ".venv" / "bin" / "uvicorn"), "--factory", "portal.api.app:create_app",
                                   "--host", "127.0.0.1", "--port", "8010"], cwd=ROOT, env=env,
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        wait_health()
        log("setup", "sandbox API up on 8010")
        with sync_playwright() as pw:
            browser = pw.chromium.launch(channel="chrome", headless=True)
            walk = Walk(browser, passwords, args.shots, workspace, scenario)
            try:
                inv, edt = walk.run()
            except Exception as error:
                log("failure", f"{type(error).__name__}: {str(error).splitlines()[0]}")
                walk.failure_shots()
                raise
            finally:
                for note in walk.notes:
                    log("ok", note)
                browser.close()
        commits = subprocess.run(["git", "-C", str(workspace.root), "log", "--format=%an <%ae> | %s"],
                                 capture_output=True, text=True).stdout.strip().splitlines()
        for line in commits:
            log("commit", line)
        since = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(started - 5))
        records = [r for r in Audit().search() if r.get("at", "") >= since]
        for r in sorted(records, key=lambda r: r["at"]):
            log("audit", f"{r['at']} {r.get('person', '-')} {r.get('action')} {r.get('target', '')} "
                         f"{r['result']} {r.get('commit', '')[:10]}")
        approve = [r for r in records if r.get("action") == "approve" and r.get("target") == inv and r["result"] == "ok"]
        assert approve and approve[0].get("commit"), "no audit record of the approval with its commit"
        refused = [r for r in records if r.get("action") == "approve" and r.get("target") == edt
                   and r["result"] == "refused"]
        assert refused, "no audit record of the refused approval"
        log("done", "walkthrough passed")
        return 0
    finally:
        if server is not None:
            server.terminate()
            server.wait(timeout=20)
        if "tests_index" in locals():
            facts.call("DELETE", f"{tests_index}?ignore_unavailable=true")
        log("teardown", "restoring the normal load of the stores")
        assert load(source, graph, facts)["consistent"]
        tmp.cleanup()


if __name__ == "__main__":
    sys.exit(main())
