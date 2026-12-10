"""The portal screens in a real browser, with the three test users (group 7 of ontology-portal).

Needs the portal running (launch configurations portal-api and portal-web), the
keycloak service and the users of portal/keycloak/create_users.py; skipped otherwise.
It logs in through the Keycloak page with the test passwords from .env, which it
reads itself and never prints.

Only actions that write nothing to the repository run here: the portal works on the
project itself, so saving a case, trialing or approving would commit to it. Those
flows are covered by the API tests, which run on copies.
"""
import os
import re
import unittest
import urllib.request
from pathlib import Path

from context.stores import config

WEB = "http://127.0.0.1:5173"
ROOT = Path(__file__).resolve().parent.parent
ROLES = ("reader", "tester", "approver")


def up(url):
    try:
        with urllib.request.urlopen(url, timeout=3):
            return True
    except OSError:
        return False


def ready():
    c = config()
    return (up(f"{WEB}/") and up(f"{WEB}/api/health") and up("http://127.0.0.1:8080/realms/context-graph")
            and all(c.get(f"PORTAL_{r.upper()}_PASSWORD") for r in ROLES))


@unittest.skipUnless(ready(), "portal, keycloak or test users are not up")
class Screens(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from playwright.sync_api import sync_playwright
        cls.pw = sync_playwright().start()
        cls.browser = cls.pw.chromium.launch(channel="chrome", headless=True)
        cls.passwords = {r: config()[f"PORTAL_{r.upper()}_PASSWORD"] for r in ROLES}
        cls.shots = os.environ.get("PORTAL_UI_SHOTS")

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()

    def login(self, role):
        context = self.browser.new_context(viewport={"width": 1400, "height": 1000})
        page = context.new_page()
        page.goto(f"{WEB}/")
        page.wait_for_selector("#username", timeout=15000)
        page.fill("#username", role)
        page.fill("#password", self.passwords[role])
        page.click("#kc-login")
        page.wait_for_selector("[data-testid=who]", timeout=15000)
        self.addCleanup(context.close)
        return page

    def shot(self, page, name):
        if self.shots:
            page.screenshot(path=os.path.join(self.shots, f"{name}.png"), full_page=True)

    def nav(self, page):
        return page.locator("header nav a").all_inner_texts()

    # 7.1
    def test_each_role_sees_only_its_actions(self):
        expected = {"reader": ["Grafo", "Travessia", "Ontologia", "Editor", "Propostas", "Casos", "Triagem",
                               "Caminhos de ataque", "Investigar"],
                    "tester": ["Grafo", "Travessia", "Cypher", "Ontologia", "Editor", "Propostas", "Casos", "Agente",
                               "Triagem", "Caminhos de ataque", "Investigar"]}
        expected["approver"] = expected["tester"]
        names = {"reader": "leitor", "tester": "testador", "approver": "aprovador"}
        for role in ROLES:
            with self.subTest(role=role):
                page = self.login(role)
                self.assertEqual(self.nav(page), expected[role])
                who = page.inner_text("[data-testid=who]")
                self.assertIn(f"Test {role.capitalize()}", who)
                self.assertIn(names[role], who)
                page.goto(f"{WEB}/#proposals")
                page.locator("[data-testid=proposal-list] tbody tr").first.click()
                page.wait_for_selector("[data-testid=proposal-detail]")
                detail = page.inner_text("[data-testid=proposal-detail]")
                self.assertEqual("Pôr em teste" in detail, role != "reader")
                self.assertEqual("Aprovar" in detail, role == "approver")
                # background-computations 4.2: the last discovery, and the recompute button for the tester.
                self.assertIn("Descoberta", page.inner_text("[data-testid=last-discovery]"))
                self.assertEqual(page.locator("[data-testid=recompute-discovery]").count(), 0 if role == "reader" else 1)
                self.shot(page, f"proposals-{role}")
                page.goto(f"{WEB}/#cypher")
                self.assertEqual(page.locator("[data-testid=cypher-query]").count(), 0 if role == "reader" else 1)

    # cypher-assistant 6.3: the question field for the tester; the query goes to the editor and runs only on click.
    def test_cypher_assistant(self):
        page = self.login("tester")
        page.goto(f"{WEB}/#cypher")
        page.wait_for_selector("[data-testid=cypher-assistant]")
        if page.locator("[data-testid=cypher-assistant-off]").count():
            self.assertTrue(page.is_disabled("[data-testid=cypher-question]"))
            self.shot(page, "cypher-assistant-off")
            return
        page.fill("[data-testid=cypher-question]", "Quais workloads rodam no cluster eks-pagamentos?")
        page.click("[data-testid=cypher-ask]")
        page.wait_for_selector("[data-testid=cypher-answer]", timeout=90000)
        query = page.input_value("[data-testid=cypher-query]")
        self.assertIn("RUNS_ON", query)
        self.assertIn("eks-pagamentos", query)
        self.assertEqual(page.locator("table").count(), 0)  # nothing ran yet
        page.click("[data-testid=run-cypher]")
        page.wait_for_selector("table tbody tr", timeout=15000)
        self.assertIn("api-checkout", page.inner_text("table"))
        self.shot(page, "cypher-assistant")

    def test_every_screen_says_what_it_is_for(self):
        page = self.login("tester")
        for screen in ("graph", "traversal", "cypher", "ontology", "editor", "proposals", "cases", "agent", "triage",
                       "attack-paths", "investigate"):
            with self.subTest(screen=screen):
                page.goto(f"{WEB}/#{screen}")
                intro = page.wait_for_selector("[data-testid=page-intro]", timeout=15000)
                self.assertGreater(len(intro.inner_text()), 60)
        page.goto(f"{WEB}/#cases")
        page.wait_for_selector("[data-testid=page-intro]")
        page.click("[data-testid=page-intro] summary")
        concepts = page.inner_text("[data-testid=page-intro] dl")
        for term in ("Caso", "Proposta", "Em teste"):
            self.assertIn(term, concepts)
        self.shot(page, "intro-cases")

    # 7.2
    def test_graph_expand_api_checkout(self):
        page = self.login("reader")
        page.goto(f"{WEB}/#graph")
        page.fill("[data-testid=entity-query]", "api-checkout")
        page.click("text=Buscar")
        page.locator("tr.clickable", has_text="Workload").first.click()
        page.wait_for_selector("text=vizinhos de")
        text = page.inner_text("main")
        self.assertRegex(text, r"Mostrando \d+ de \d+ vizinhos de api-checkout")
        relationships = page.locator("label", has_text="Relação").locator("select").inner_text()
        self.assertIn("HAS_ADDRESS", relationships)
        self.assertIn("RUNS_ON", relationships)
        self.assertGreater(page.locator("canvas").count(), 0)
        self.shot(page, "graph")
        # Zoom buttons and bar: each button moves the bar, and the bar moves the zoom.
        bar = lambda: int(page.input_value("[data-testid=zoom-bar]"))
        start = bar()
        page.click("[data-testid=zoom-in]")
        page.wait_for_function(f"() => +document.querySelector('[data-testid=zoom-bar]').value > {start}")
        page.click("[data-testid=zoom-out]")
        page.click("[data-testid=zoom-out]")
        page.wait_for_function(f"() => +document.querySelector('[data-testid=zoom-bar]').value < {start}")
        page.fill("[data-testid=zoom-bar]", "90")
        self.assertEqual(bar(), 90)
        page.click("[data-testid=zoom-fit]")
        page.wait_for_function("() => +document.querySelector('[data-testid=zoom-bar]').value !== 90")

    # observed-access-view 4.1
    def test_graph_observed_access(self):
        page = self.login("reader")
        page.goto(f"{WEB}/#graph")
        # A workload has no observed accesses: the block does not show up.
        page.fill("[data-testid=entity-query]", "api-checkout")
        page.click("text=Buscar")
        page.locator("tr.clickable", has_text="Workload").first.click()
        page.wait_for_selector("text=vizinhos de")
        self.assertEqual(page.locator("[data-testid=observed-access]").count(), 0)
        # The card receipts bucket, in the one-day window that ends at the alert.
        page.fill("[data-testid=entity-query]", "comprovantes-pagamentos")
        page.click("text=Buscar")
        page.locator("tr.clickable", has_text="Bucket").first.click()
        page.wait_for_selector("[data-testid=observed-access]")
        self.assertEqual(page.input_value("[data-testid=observed-window]"), "P1D")
        page.fill("[data-testid=observed-at]", "2026-11-20T03:12:00Z")
        page.click("[data-testid=observed-run]")
        page.wait_for_selector("[data-testid=observed-legend]")
        legend = page.inner_text("[data-testid=observed-legend]")
        for expected in ("2026-11-19T03:12:00Z", "3 pares", "102 acessos", "2 com permissão",
                         "1 sem permissão no grafo", "1 acesso sem ator", "ana.exemplo"):
            self.assertIn(expected, legend)
        # cloudtrail-denied-calls: the denied reads come apart, never as an edge.
        denied = page.inner_text("[data-testid=observed-denied]")
        for expected in ("2 tentativas negadas", "api-antifraude-role → comprovantes-pagamentos", "AccessDenied (2)"):
            self.assertIn(expected, denied)
        classes = page.evaluate("""() => { const cy = window.__cyGraphs.filter(g => !g.destroyed()).at(-1);
            return cy.edges().map(e => [e.data('raw').relationship, e.data('raw').from.split('/').pop(), e.classes().join(' ')]); }""")
        marked = {(r, who): c for r, who, c in classes}
        self.assertIn("not-permitted", marked[("ACCESSED", "api-antifraude-role")])
        self.assertIn("observed", marked[("ACCESSED", "worker-conciliacao-role")])
        self.assertNotIn("not-permitted", marked[("ACCESSED", "worker-conciliacao-role")])
        self.assertIn("unused", marked[("ACCESSES", "ana.exemplo")])
        page.evaluate("""() => { const cy = window.__cyGraphs.filter(g => !g.destroyed()).at(-1);
            cy.edges().filter(e => e.data('raw').relationship === 'ACCESSED' && e.data('raw').from.endsWith('worker-conciliacao-role'))[0].emit('tap'); }""")
        details = page.inner_text("[data-testid=observed-details]")
        for expected in ("log (índice data_access)", "60", "60 exclusões", "nível write", "cloudtrail_data"):
            self.assertIn(expected, details)
        self.shot(page, "graph-observed-access")
        # Searching another entity drops them.
        page.click("text=Buscar")
        page.wait_for_function("() => !document.querySelector('[data-testid=observed-legend]')")

    # 7.3 (without saving the case)
    def test_traversal_hop_by_hop_and_ambiguous(self):
        page = self.login("tester")
        page.goto(f"{WEB}/#traversal")
        page.click("[data-testid=run-traversal]")
        page.wait_for_selector("[data-testid=hops]")
        hops = page.locator("[data-testid=hops] button").all_inner_texts()
        self.assertIn("1. resource (1)", hops)
        self.assertIn("api-checkout", page.inner_text("[data-testid=hop-detail]"))
        page.click("text=avançar ▶")
        self.assertIn("scope", page.inner_text("[data-testid=hop-detail]"))
        page.click("text=◀ voltar")
        self.assertIn("resource", page.inner_text("[data-testid=hop-detail]"))
        self.shot(page, "traversal")
        page.locator("[data-testid=hops] button", has_text="reach (").click()
        self.shot(page, "traversal-reach")
        page.fill("[data-testid=traversal-network]", "")
        page.click("[data-testid=run-traversal]")
        page.wait_for_selector("text=O observável é ambíguo")
        self.assertEqual(page.locator("text=Escolher").count(), 2)

    # attack-paths 5.3
    def test_attack_paths_screen(self):
        page = self.login("reader")
        page.goto(f"{WEB}/#attack-paths")
        page.wait_for_selector("[data-testid=paths] tbody tr", timeout=30000)
        rows = page.locator("[data-testid=paths] tbody tr")
        self.assertEqual(rows.count(), 6)
        self.assertIn("lb-api-checkout", rows.first.inner_text())
        self.assertIn("80", rows.first.inner_text())
        detail = page.inner_text("[data-testid=path-detail]")
        for expected in ("exploit público", "ACH-SYNT-00001", "sg-0a1b-checkout-443", "acesso write"):
            self.assertIn(expected, detail)
        self.assertIn("Dados de cartão", page.inner_text("[data-testid=jewel]"))
        # The detail re-renders after the click: wait for the new path before reading it.
        rows.nth(4).click()
        page.locator("[data-testid=path-detail]", has_text="potencial").wait_for(timeout=10000)
        # lateral-movement 3.2: the lateral path, with its badge, the connection and the fifth factor.
        lateral = rows.nth(3)
        self.assertEqual(lateral.locator("[data-testid=lateral-badge]").count(), 1)
        self.assertIn("api-checkout → api-antifraude", lateral.inner_text())
        self.assertEqual(page.locator("[data-testid=paths] [data-testid=lateral-badge]").count(), 1)
        lateral.click()
        page.locator("[data-testid=path-detail]", has_text="Prioridade 24").wait_for(timeout=10000)
        detail = page.inner_text("[data-testid=path-detail]")
        for expected in ("Prioridade 24", "salto lateral 0.4", "CONNECTS_TO porta 8080/tcp", "1 fluxo(s), 3120 bytes",
                         "visto de 2026-11-20T03:10:00Z a 2026-11-20T03:10:05Z", "Segundo recurso (salto lateral)"):
            self.assertIn(expected, detail)
        self.shot(page, "attack-paths-lateral")
        rows.first.click()
        self.shot(page, "attack-paths")

    # crown-jewel-suggestions 4.3: the block for every reader; the Propor button only for testers,
    # opening the editor with the declaration drafted.
    def test_crown_jewel_suggestions(self):
        page = self.login("reader")
        page.goto(f"{WEB}/#attack-paths")
        page.wait_for_selector("[data-testid=jewel-suggestion]", timeout=30000)
        block = page.inner_text("[data-testid=jewel-suggestions]")
        self.assertIn("5 sugestão(ões)", block)
        first = page.locator("[data-testid=jewel-suggestion]").first.inner_text()
        self.assertIn("db-pagamentos-dev", first)
        self.assertIn("nome com pagamento", first)
        self.assertIn("classificação pii", block)
        self.assertEqual(page.locator("[data-testid=propose-jewel]").count(), 0)
        page = self.login("tester")
        page.goto(f"{WEB}/#attack-paths")
        page.wait_for_selector("[data-testid=propose-jewel]", timeout=30000)
        self.shot(page, "crown-jewel-suggestions")
        page.locator("[data-testid=propose-jewel]").first.click()
        page.wait_for_selector("[data-testid=suggestion-notice]", timeout=30000)
        self.assertIn("db-pagamentos-dev", page.inner_text("[data-testid=suggestion-notice]"))
        self.assertEqual(page.input_value("[data-testid=edit-summary]"), "Pote de ouro sugerido: db-pagamentos-dev")
        text = page.evaluate("window.__coglEditor.getModel().getValue()")
        self.assertIn("id: db-pagamentos-dev", text)
        self.assertIn("dados-de-cartao", text)  # the existing declaration is kept
        # lsp-registered-grammars 3.2: the draft follows the grammar; without `reason`, the error shows before saving.
        page.wait_for_selector("text=servidor de linguagem conectado", timeout=30000)
        page.wait_for_selector("text=0 erro(s)", timeout=15000)
        page.evaluate("""() => {
            const model = window.__coglEditor.getModel();
            model.setValue(model.getValue().replace(/    reason: >\\n      \\(por que[^\\n]*\\n(?![\\s\\S]*    reason: >\\n      \\(por que)/, ''));
        }""")
        page.wait_for_selector("text=/[1-9]\\d* erro\\(s\\)/", timeout=15000)
        self.assertNotIn("(por que este recurso", page.evaluate("window.__coglEditor.getModel().getValue()"))

    # investigation-agent 5.4: the session is scripted (no model); the expansions hit the real API.
    def test_investigation_screen(self):
        import json
        from pathlib import Path
        c = json.loads((Path(__file__).resolve().parent.parent / "data" / "synthetic" / "scenario.json").read_text(encoding="utf-8"))
        e = c["expected"]
        resource = {"id": e["resource"], "type": "Workload", "name": "api-checkout"}
        identity = {"id": e["identity"], "type": "WorkloadIdentity", "name": "api-checkout-role"}
        answered = {"text": "quais service accounts o api-checkout usa?", "person": "tester", "at": "2026-12-01T10:00:00Z",
                    "status": "answered", "stop": "delivered", "rounds": 2, "seconds": 9.1,
                    "usage": {"input_tokens": 1200, "output_tokens": 300}, "ask": None,
                    "answer": {"markdown": "Usa a **api-checkout-role**.", "cited_ids": [e["identity"], "INVENTADO"],
                               "unverified_ids": ["INVENTADO"],
                               "unanswered": [{"question": "conexões de rede", "gap": "model", "suggestion": "fluxos"}]},
                    "graphs": [{"title": "Service accounts do api-checkout", "nodes": [resource, identity],
                                "edges": [{"from": e["resource"], "to": e["identity"], "relationship": "USES_IDENTITY",
                                           "source": "compute_inventory"}], "refused": [], "not_found": [], "omitted": 0}],
                    "queries": [{"tool": "search_facts_query", "input": {"index": "findings", "query": None, "aggs": None,
                                                                         "size": 50},
                                 "returned": 50, "total": 214, "omitted": 164}],
                    "plans": [{"types": ["Workload", "Identity"], "relationships": ["USES_IDENTITY"], "stores": ["graph"],
                               "approach": "cypher", "reason": "USES_IDENTITY é aresta do grafo"}],
                    "delegations": [
                        {"specialist": "triage", "input": {"type": "NetworkAddress", "value": "10.20.3.17"},
                         "status": "complete", "stop": "delivered", "run": "tri-ui", "seconds": 20, "rounds": 3,
                         "usage": {"input_tokens": 900, "output_tokens": 200}, "queries": [], "tool_calls": [],
                         "pattern": "TRIAGEM-IP", "report": {"context": "Recurso **api-checkout**.",
                                                             "hypotheses": [{"technique": "T1071", "label": "C2",
                                                                             "confidence": "medium"}],
                                                             "attack_paths": {"total": 2}}},
                        {"specialist": "pattern", "input": {"request": "padrão de exfiltração"}, "status": "complete",
                         "stop": "delivered", "run": "drf-ui", "seconds": 30, "rounds": 4,
                         "usage": {"input_tokens": 1500, "output_tokens": 400}, "queries": [], "tool_calls": [],
                         "draft": {"technique": "TRIAGEM-UI2", "yaml": "technique: TRIAGEM-UI2\n", "rationale": "por quê"},
                         "server_check": {"technique": "TRIAGEM-UI2", "status": "new", "errors": []},
                         "ready_for_editor": True}]}
        waiting = {"text": "o que é o 10.20.3.17?", "person": "tester", "at": "2026-12-01T10:05:00Z", "status": "waiting",
                   "stop": "waiting", "rounds": 1, "seconds": 3, "usage": {"input_tokens": 900, "output_tokens": 80},
                   "answer": None, "graphs": [], "queries": [],
                   "ask": {"question": "Qual rede?", "options": ["vpc-pagamentos-prod", "vpc-synt-analytics-prod"]}}
        session = {"id": "inv-ui", "title": "Teste", "person": "tester", "at": c["at"], "proposal": None, "state": "waiting",
                   "usage": {"input_tokens": 2100}, "turns": [answered, waiting], "pending": waiting["ask"]}
        sent = []
        reply = lambda route, body, code=200: route.fulfill(status=code, content_type="application/json", body=json.dumps(body))
        page = self.login("tester")
        page.route("**/api/agent/status", lambda r: reply(r, {"enabled": True, "model": "m", "max_rounds": 15, "max_seconds": 180,
                                                              "sends_data_to": "Anthropic API"}))
        page.route("**/api/investigations", lambda r: reply(r, {"investigations": [
            {"id": "inv-ui", "title": "Teste", "person": "tester", "state": "waiting", "updated": "2026-12-01T10:05:00Z"}],
            "total": 3}))
        page.route("**/api/investigations/inv-ui", lambda r: reply(r, session))
        page.route("**/api/investigations/inv-ui/messages", lambda r: (sent.append(r.request.post_data_json),
                                                                       reply(r, {"job_id": "job-inv", "state": "running"}, 202)))
        page.route("**/api/jobs/job-inv", lambda r: reply(r, {"id": "job-inv", "action": "x", "target": "x", "state": "ok",
                                                              "result": {}}))
        page.goto(f"{WEB}/#investigate")
        page.wait_for_selector("[data-testid=investigation-item]")
        self.assertIn("mostrando 1 de 3 investigações", page.inner_text("aside"))
        page.click("[data-testid=investigation-item]")
        page.wait_for_selector("[data-testid=answer]")
        answer = page.inner_text("[data-testid=answer]")
        for expected in ("api-checkout-role", "INVENTADO · não comprovado", "falta de modelo"):
            self.assertIn(expected, answer)
        page.click("text=Plano do agente (1)")
        plan = page.inner_text("[data-testid=plan]")
        for expected in ("Cypher", "tipos: Workload", "USES_IDENTITY", "é aresta do grafo"):
            self.assertIn(expected, plan)
        page.click("text=Consultas rodadas (1)")
        self.assertIn("mostrando 50 de 214 documentos", page.inner_text("[data-testid=query]"))
        # Explore: select the identity, expand it, bring the facts of the resource, ask about a node.
        tap = "id => { const cy = window.__cyGraphs.filter(g => !g.destroyed() && g.getElementById(id).length).at(-1); cy.getElementById(id).emit('tap'); }"
        count = "() => window.__cyGraphs.filter(g => !g.destroyed()).map(g => g.nodes().length)"
        page.evaluate(tap, e["identity"])
        page.click("[data-testid=expand-node]")
        page.wait_for_selector("[data-testid=expansion]")
        self.assertIn("Vizinhos de", page.inner_text("[data-testid=expansion]"))
        self.assertGreater(max(page.evaluate(count)), 2)
        page.evaluate(tap, e["resource"])
        page.click("[data-testid=node-facts]")
        page.wait_for_function("() => document.querySelector('[data-testid=expansion]').innerText.includes('achados abertos')")
        page.click("[data-testid=ask-about-node]")
        self.assertIn(e["resource"], page.input_value("[data-testid=investigation-text]"))
        self.shot(page, "investigate")
        # The pending question: an option sends it as the reply.
        page.click("[data-testid=ask-option] >> nth=0")
        page.wait_for_function("() => true")
        self.assertEqual(sent[-1], {"reply": "vpc-pagamentos-prod"})
        # Delegations: the triage summary, and a pattern draft that opens in the editor.
        delegations = page.locator("[data-testid=delegation]")
        self.assertEqual(delegations.count(), 2)
        self.assertIn("Triagem", delegations.nth(0).inner_text())
        delegations.nth(1).locator("summary").click()
        page.click("[data-testid=delegation-open-editor]")
        page.wait_for_selector("[data-testid=draft-notice]", timeout=30000)
        self.assertIn("patterns/TRIAGEM-UI2.yaml", page.inner_text("[data-testid=draft-notice]"))

    # observed-access-view 4.2
    def test_investigation_observed_access(self):
        import json
        c = json.loads((ROOT / "data" / "synthetic" / "scenario.json").read_text(encoding="utf-8"))
        bucket = {"id": "arn:aws:s3:::comprovantes-pagamentos", "type": "Bucket", "name": "comprovantes-pagamentos"}
        fact = {"id": "f-ui-1", "type": "Finding", "name": "achado", "fact": True, "severity": "high"}
        turn = {"text": "quem mexeu no bucket?", "person": "tester", "at": "2026-12-01T10:00:00Z", "status": "answered",
                "stop": "delivered", "rounds": 1, "seconds": 2, "usage": {"input_tokens": 10, "output_tokens": 5}, "ask": None,
                "answer": {"markdown": "Veja o grafo.", "cited_ids": [], "unverified_ids": [], "unanswered": []},
                "graphs": [{"title": "Bucket", "nodes": [bucket, fact],
                            "edges": [{"from": fact["id"], "to": bucket["id"], "relationship": "AFFECTS", "fact": True}],
                            "refused": [], "not_found": [], "omitted": 0}], "queries": []}
        session = {"id": "inv-obs", "title": "Obs", "person": "tester", "at": c["at"], "proposal": None, "state": "answered",
                   "usage": {"input_tokens": 10}, "turns": [turn], "pending": None}
        sent = []
        reply = lambda route, body, code=200: route.fulfill(status=code, content_type="application/json", body=json.dumps(body))
        page = self.login("tester")
        page.route("**/api/agent/status", lambda r: reply(r, {"enabled": True, "model": "m", "max_rounds": 15, "max_seconds": 180,
                                                              "sends_data_to": "Anthropic API"}))
        page.route("**/api/investigations", lambda r: reply(r, {"investigations": [
            {"id": "inv-obs", "title": "Obs", "person": "tester", "state": "answered", "updated": "2026-12-01T10:00:00Z"}], "total": 1}))
        page.route("**/api/investigations/inv-obs", lambda r: reply(r, session))
        page.route("**/api/investigations/inv-obs/messages", lambda r: (sent.append(r.request.post_data_json),
                                                                        reply(r, {"job_id": "x", "state": "running"}, 202)))
        page.goto(f"{WEB}/#investigate")
        page.click("[data-testid=investigation-item]")
        page.wait_for_selector("[data-testid=explorable-graph]")
        tap = "id => { const cy = window.__cyGraphs.filter(g => !g.destroyed() && g.getElementById(id).length).at(-1); cy.getElementById(id).emit('tap'); }"
        page.evaluate(tap, fact["id"])
        self.assertEqual(page.locator("[data-testid=node-observed]").count(), 0)
        page.evaluate(tap, bucket["id"])
        page.click("[data-testid=node-observed]")
        page.wait_for_function("() => (document.querySelector('[data-testid=expansion]')?.innerText ?? '').includes('Acessos observados')")
        text = page.inner_text("[data-testid=expansion]")
        for expected in ("3 pares", "1 sem permissão no grafo", "1 sem ator", c["at"]):
            self.assertIn(expected, text)
        accessed = page.evaluate("""id => { const cy = window.__cyGraphs.filter(g => !g.destroyed() && g.getElementById(id).length).at(-1);
            return cy.edges().filter(e => e.data('raw').relationship === 'ACCESSED').length; }""", bucket["id"])
        self.assertEqual(accessed, 3)
        self.assertEqual(sent, [])

    # bounded-lists 3.2
    def test_cut_lists_say_how_much_is_shown(self):
        page = self.login("reader")
        page.goto(f"{WEB}/#traversal")
        page.click("[data-testid=run-traversal]")
        page.wait_for_selector("[data-testid=facts-repository_findings]")
        group = page.inner_text("[data-testid=facts-repository_findings]")
        self.assertRegex(group, r"mostrando 8 de \d+")
        page.locator("[data-testid=facts-repository_findings] button").click()
        self.assertNotIn("mostrando", page.inner_text("[data-testid=facts-repository_findings] [data-testid=shown]"))
        page.goto(f"{WEB}/#graph")
        page.fill("[data-testid=entity-query]", "pagamentos")
        page.click("text=Buscar")
        page.wait_for_selector("[data-testid=shown]")
        self.assertRegex(page.inner_text("[data-testid=shown]"), r"mostrando 20 de \d+ entidades")

    def test_traversal_from_a_resource_by_name(self):
        page = self.login("reader")
        page.goto(f"{WEB}/#traversal")
        page.select_option("[data-testid=traversal-pattern]", "TRIAGEM-RECURSO")
        self.assertEqual(page.locator("[data-testid=traversal-network]").count(), 0)
        page.fill("[data-testid=traversal-value]", "api-check")
        page.wait_for_function("() => document.querySelectorAll('#traversal-suggestions option').length > 0")
        page.fill("[data-testid=traversal-value]", "api-checkout")
        page.click("[data-testid=run-traversal]")
        page.wait_for_selector("text=O observável é ambíguo")
        self.assertIn("pagamentos-dev", page.inner_text("main"))
        page.locator("div.row", has_text="pagamentos-prod").locator("[data-testid=choose-candidate]").click()
        page.wait_for_selector("[data-testid=hops]")
        self.assertIn("1. scope (1)", page.locator("[data-testid=hops] button").all_inner_texts())
        self.assertIn("INC-SYNT-0001", page.inner_text("aside"))
        self.shot(page, "traversal-resource")

    # 7.4
    def test_cypher_and_ontology(self):
        page = self.login("tester")
        page.goto(f"{WEB}/#cypher")
        page.fill("[data-testid=cypher-query]", "MATCH (n:Workload) RETURN n.name AS name LIMIT 5")
        page.click("[data-testid=run-cypher]")
        page.wait_for_selector("[data-testid=shown]")
        self.assertEqual(page.inner_text("[data-testid=shown]"), "5 linhas")
        page.fill("[data-testid=cypher-query]", "CREATE (n:PortalUiTest) RETURN n")
        page.click("[data-testid=run-cypher]")
        page.wait_for_selector("[role=alert]")
        self.assertIn("only runs read queries", page.inner_text("[role=alert]"))
        self.shot(page, "cypher")
        page.goto(f"{WEB}/#ontology")
        page.wait_for_selector("[data-testid=history]")
        main = page.inner_text("main")
        self.assertIn("Tipos · versão", main)
        self.assertIn("Defeitos do grafo", main)
        self.assertIn("USES_IDENTITY", main)
        # background-computations 4.3: the defects come from the kept result, with when and over which change.
        page.wait_for_selector("[data-testid=computed-defects]:has-text('Calculado em')", timeout=60000)
        self.assertIn("sobre a carga", page.inner_text("[data-testid=computed-defects]"))
        self.assertEqual(page.locator("[data-testid=recompute-defects]").count(), 1)
        self.shot(page, "ontology")
        # A change made with another ontology folder: the result is stale and the portal does not recompute alone.
        from context import computations
        from context.stores import Facts
        computations.mark(Facts(), "source", ROOT / "experiments", detail="ui-test", version="0.0.0")
        try:
            page.reload()
            note = page.wait_for_selector("[data-testid=computed-defects]:has-text('desatualizado')", timeout=30000)
            self.assertIn("outra pasta de ontologia", note.inner_text())
        finally:  # a change of the portal's own folder, so the result is current again
            computations.mark(Facts(), "source", None, detail="ui-test")

    # 7.5 (without saving the edit)
    def test_editor_with_the_language_server(self):
        page = self.login("tester")
        page.goto(f"{WEB}/#editor")
        page.wait_for_selector("text=servidor de linguagem conectado", timeout=30000)
        page.locator("[data-testid=editor] .view-lines").first.click()
        page.keyboard.press("Control+Home")
        page.keyboard.press("End")
        page.keyboard.press("Enter")
        page.keyboard.type("storge: graph")
        page.wait_for_selector("text=/[1-9]\\d* erro\\(s\\)/", timeout=15000)
        page.locator("[data-testid=editor] .view-line span", has_text="storge").last.hover()
        hover = page.wait_for_selector(".monaco-hover:not(.hidden)", timeout=15000)
        self.assertIn("storge: unknown key", hover.inner_text())
        page.mouse.move(5, 5)
        # Hover on a keyword: its documentation, with the link to the reference served by the portal.
        page.locator("[data-testid=editor] .view-line span", has_text="version").first.hover()
        page.wait_for_selector(".monaco-hover:not(.hidden) a", timeout=15000)
        links = page.eval_on_selector_all(".monaco-hover:not(.hidden) a", "els => els.map(e => e.getAttribute('data-href') || e.href)")
        self.assertTrue(any("/api/docs/cogl/reference/ontology/#version" in (l or "") for l in links), links)
        page.mouse.move(5, 5)
        # Autocomplete of the types of the ontology.
        page.evaluate("""() => {
            const ed = window.__coglEditor, model = ed.getModel();
            const line = model.getLinesContent().indexOf('types:') + 2;
            ed.executeEdits('test', [{range: {startLineNumber: line, startColumn: 1, endLineNumber: line, endColumn: 1},
                                      text: '  Laptop: {is_a: Comp}\\n'}]);
            ed.setPosition({lineNumber: line, column: '  Laptop: {is_a: Comp'.length + 1});
            ed.revealLineInCenter(line);
            ed.focus();
        }""")
        page.keyboard.press("Control+Space")
        widget = page.wait_for_selector(".suggest-widget.visible", timeout=15000)
        self.assertIn("Compute", widget.inner_text())
        self.shot(page, "editor")
        self.assertTrue(page.locator("[data-testid=save-edit]").count())
        # The edited file is marked in the picker.
        self.assertIn("ontology.yaml ●", page.inner_text("[data-testid=file-picker]"))
        page.click("[data-testid=file-picker]")
        page.fill("[data-testid=file-search]", "snyk")
        page.keyboard.press("Enter")
        self.assertIn("adapters/snyk.yaml", page.inner_text("[data-testid=file-picker]"))
        self.assertIn("adapters change only through", page.inner_text("main"))

    def test_editor_file_picker_groups_and_search(self):
        page = self.login("reader")
        page.goto(f"{WEB}/#editor")
        page.wait_for_selector("text=servidor de linguagem conectado", timeout=30000)
        page.click("[data-testid=file-picker]")
        headings = page.eval_on_selector_all(".picker-heading", "els => els.map(e => e.textContent)")
        self.assertEqual([h.split(" ")[0] for h in headings][:1], ["Ontologia"])
        names = " | ".join(headings)
        for group in ("Ontologia", "Padrões MITRE ATT&CK", "Padrões próprios", "Adaptadores"):
            self.assertIn(group, names)
        attack = page.locator(".picker-item[data-path^='patterns/T1']").count()
        self.assertGreater(attack, 0)
        # ATT&CK techniques and own patterns never mix.
        own = page.eval_on_selector_all(".picker-item[data-path^='patterns/']", "els => els.map(e => e.dataset.path)")
        self.assertIn("patterns/TRIAGEM-IP.yaml", own)
        # Search by name, without accents: the triage pattern of an internal address.
        page.fill("[data-testid=file-search]", "endereco interno")
        items = page.eval_on_selector_all(".picker-item", "els => els.map(e => e.dataset.path)")
        self.assertEqual(items, ["patterns/TRIAGEM-IP.yaml"])
        mine = [p for p in own if not re.match(r"patterns/T\d{4}", p)]
        self.assertIn(f"1 de {len(mine)}", page.text_content(".picker-heading"))
        self.assertRegex(page.inner_text(".picker-foot"), r"^1 de \d+ arquivos")
        self.shot(page, "editor-picker-search")
        page.keyboard.press("Enter")
        self.assertIn("patterns/TRIAGEM-IP.yaml", page.inner_text("[data-testid=file-picker]"))
        value = page.evaluate("() => window.__coglEditor.getModel().getValue()")
        self.assertIn("technique: TRIAGEM-IP", value)
        # Search by technique ID, and nothing found says so.
        page.click("[data-testid=file-picker]")
        page.fill("[data-testid=file-search]", "T1071")
        self.assertEqual(page.eval_on_selector_all(".picker-item", "els => els.map(e => e.dataset.path)"), ["patterns/T1071.yaml"])
        page.fill("[data-testid=file-search]", "nada-disso")
        self.assertIn("Nenhum arquivo", page.inner_text(".picker-menu"))
        page.keyboard.press("Escape")
        self.assertEqual(page.locator(".picker-menu").count(), 0)

    def test_reader_editor_is_read_only(self):
        page = self.login("reader")
        page.goto(f"{WEB}/#editor")
        page.wait_for_selector("text=servidor de linguagem conectado", timeout=30000)
        self.assertEqual(page.locator("[data-testid=save-edit]").count(), 0)
        self.assertIn("exige o papel testador", page.inner_text("main"))

    # 7.7
    def test_agent_off_without_key(self):
        if config().get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_API_KEY"):
            self.skipTest("an API key is configured")
        page = self.login("tester")
        page.goto(f"{WEB}/#agent")
        page.wait_for_selector("[data-testid=agent-off]")
        self.assertIn("ANTHROPIC_API_KEY", page.inner_text("[data-testid=agent-off]"))
        self.assertTrue(page.locator("[data-testid=run-agent]").is_disabled())

    # triage-and-pattern-assistant 6.4: the screens with scripted runs (the browser answers /api/agent/*
    # and /api/jobs/* itself, so no model is called and nothing is saved).
    def scripted(self, page, result):
        import json
        status = {"enabled": True, "model": "claude-opus-5-5", "reason": None, "max_rounds": 15, "max_seconds": 180,
                  "sends_data_to": "Anthropic API (synthetic data only)"}
        reply = lambda route, body, code=200: route.fulfill(status=code, content_type="application/json",
                                                            body=json.dumps(body))
        page.route("**/api/agent/status", lambda r: reply(r, status))
        page.route("**/api/agent/runs?*", lambda r: reply(r, {"runs": []}))
        page.route("**/api/agent/triage", lambda r: reply(r, {"job_id": "job-ui", "state": "running"}, 202))
        page.route("**/api/agent/pattern", lambda r: reply(r, {"job_id": "job-ui", "state": "running"}, 202))
        page.route("**/api/jobs/job-ui", lambda r: reply(r, {"id": "job-ui", "action": "x", "target": "x",
                                                            "state": "ok", "result": result}))

    RUN = {"status": "complete", "stop": "delivered", "model": "claude-opus-5-5", "rounds": 3, "seconds": 20.5,
           "usage": {"input_tokens": 1000, "output_tokens": 300}, "answer": None, "tool_calls": []}

    def test_triage_report(self):
        page = self.login("tester")
        self.scripted(page, {**self.RUN, "run": "tri-ui", "kind": "triage", "pattern": "TRIAGEM-IP",
                             "alert": {"type": "NetworkAddress", "value": "10.20.3.17", "at": "2026-11-20T03:12:00Z",
                                       "network": "vpc-pagamentos-prod", "scope": None}, "description": "",
                             "report": {"context": "## Recurso\n**api-checkout**", "unverified_count": 1,
                                        "attack_paths": {"total": 2, "omitted": 0, "paths": [{
                                            "priority": 80, "potential": False, "crown_jewel": "Dados de cartão",
                                            "factors": {}, "exploitable_by": [{"id": "ACH-SYNT-00001", "public_exploit": True}],
                                            "steps": [{"id": "internet", "name": "internet", "type": "Internet"},
                                                      {"id": "lb", "name": "lb-api-checkout", "type": "EntryPoint"}]}, {
                                            "priority": 24, "potential": False, "lateral": True,
                                            "crown_jewel": "Dados de cartão", "factors": {}, "exploitable_by": [],
                                            "steps": [{"id": "app", "name": "api-checkout", "type": "Workload"},
                                                      {"id": "peer", "name": "api-antifraude", "type": "Workload",
                                                       "via": "CONNECTS_TO", "port": "8080"}]}]},
                                        "gaps": [
                                 {"kind": "data", "hop": "service", "description": "empty", "source": "server"}],
                                 "hypotheses": [
                                     {"technique": "T1071", "label": "C2", "confidence": "medium",
                                      "evidence_ids": ["res-1"], "unverified_ids": [], "no_evidence": False,
                                      "next_pattern": "T1071", "reasoning": "saída"},
                                     {"technique": "T1567", "label": "exfiltração", "confidence": "low",
                                      "evidence_ids": ["FND-X"], "unverified_ids": ["FND-X"], "no_evidence": True,
                                      "next_pattern": None, "next_pattern_missing": "T1567", "reasoning": "?"}]}})
        page.goto(f"{WEB}/#triage")
        page.click("[data-testid=run-triage]")
        report = page.wait_for_selector("[data-testid=triage-report]", timeout=15000)
        text = report.inner_text()
        for expected in ("api-checkout", "FND-X · não comprovado", "sem evidência", "Rodar T1071 na travessia",
                         "T1567 não existe", "falta de dados", "calculada pelo portal",
                         "internet → lb-api-checkout · Dados de cartão", "Ver na tela de caminhos de ataque",
                         "lateral api-checkout → api-antifraude"):
            self.assertIn(expected, text)
        self.assertEqual(page.locator("[data-testid=triage-paths] [data-testid=lateral-badge]").count(), 1)
        self.assertEqual(page.locator("[data-testid=triage-report] h2").count(), 1)  # markdown rendered
        self.shot(page, "triage")
        page.click("[data-testid=ask-pattern]")
        self.assertIn("T1567", page.input_value("[data-testid=pattern-request]"))
        page.click("[data-testid=tab-triage]")
        page.click("[data-testid=run-next-pattern]", timeout=15000)
        page.wait_for_selector("[data-testid=handoff-note]", timeout=15000)
        self.assertIn("#traversal", page.url)

    # more-triage-patterns 2.3: the type is chosen from the triage patterns, and choosing it fills the example.
    def test_triage_type_list(self):
        page = self.login("tester")
        page.goto(f"{WEB}/#triage")
        select = page.wait_for_selector("[data-testid=triage-type]", timeout=15000)
        groups = page.eval_on_selector_all("[data-testid=triage-type] optgroup", "gs => gs.map(g => g.label)")
        for pattern in ("TRIAGEM-CREDENCIAL", "TRIAGEM-IDENTIDADE", "TRIAGEM-IMAGEM", "TRIAGEM-IP", "TRIAGEM-RECURSO"):
            self.assertTrue(any(g.startswith(pattern) for g in groups), (pattern, groups))
        self.assertEqual(select.input_value(), "NetworkAddress")
        page.select_option("[data-testid=triage-type]", "Credential")
        self.assertEqual(page.input_value("[data-testid=triage-value]"), "AKIASYNTEXEMPLO00001")
        self.assertEqual(page.input_value("[data-testid=triage-network]"), "")
        page.select_option("[data-testid=triage-type]", "WorkloadIdentity")
        self.assertEqual(page.input_value("[data-testid=triage-value]"), "api-checkout-role")
        self.shot(page, "triage-types")

    def draft_result(self, yaml_text, errors):
        return {**self.RUN, "run": "drf-ui", "kind": "pattern_draft", "request": "x", "triage_run": None,
                "sample": None, "last_checked_draft": None, "ready_for_editor": not errors,
                "server_check": {"technique": "TRIAGEM-UI", "status": "new", "errors": errors, "warnings": [],
                                 "trial": {"skipped": "no sample alert was given"}},
                "draft": {"technique": "TRIAGEM-UI", "yaml": yaml_text, "rationale": "por quê",
                          "gaps": [{"kind": "model", "hop": None, "description": "faltam fluxos", "source": "agent"}]}}

    def test_draft_with_errors_cannot_go_to_the_editor(self):
        page = self.login("tester")
        self.scripted(page, self.draft_result("technique: TRIAGEM-UI\n", ["hops.x: unknown relationship TALKS_TO"]))
        page.goto(f"{WEB}/#triage")
        page.click("[data-testid=tab-pattern]")
        page.fill("[data-testid=pattern-request]", "um padrão")
        page.click("[data-testid=run-pattern]")
        page.wait_for_selector("[data-testid=check-errors]", timeout=15000)
        self.assertIn("TALKS_TO", page.inner_text("[data-testid=pattern-draft]"))
        self.assertEqual(page.locator("[data-testid=open-in-editor]").count(), 0)

    def test_valid_draft_opens_in_the_editor(self):
        from pathlib import Path
        text = (Path(__file__).resolve().parent.parent / "ontology" / "patterns" / "TRIAGEM-IP.yaml").read_text(
            encoding="utf-8").replace("technique: TRIAGEM-IP", "technique: TRIAGEM-UI")
        page = self.login("tester")
        self.scripted(page, self.draft_result(text, []))
        page.goto(f"{WEB}/#triage")
        page.click("[data-testid=tab-pattern]")
        page.fill("[data-testid=pattern-request]", "um padrão")
        page.click("[data-testid=run-pattern]")
        page.click("[data-testid=open-in-editor]", timeout=15000)
        page.wait_for_selector("[data-testid=draft-notice]", timeout=30000)
        self.assertIn("patterns/TRIAGEM-UI.yaml", page.inner_text("[data-testid=draft-notice]"))
        self.assertIn("TRIAGEM-UI", page.input_value("[data-testid=edit-summary]"))
        self.assertIn("patterns/TRIAGEM-UI.yaml", page.inner_text("[data-testid=file-picker]"))
        self.assertIn("Padrões próprios", page.text_content("[data-testid=file-picker]"))
        value = page.evaluate("() => window.__coglEditor.getModel().getValue()")
        self.assertIn("technique: TRIAGEM-UI", value)
        self.shot(page, "draft-in-editor")

    def test_draft_over_an_existing_pattern_shows_the_diff(self):
        from pathlib import Path
        text = (Path(__file__).resolve().parent.parent / "ontology" / "patterns" / "TRIAGEM-IP.yaml").read_text(
            encoding="utf-8").replace("Qual recurso tinha este endereço", "Que recurso tinha o endereço")
        result = self.draft_result(text, [])
        result["server_check"].update(technique="TRIAGEM-IP", status="changes_existing")
        page = self.login("tester")
        self.scripted(page, result)
        page.goto(f"{WEB}/#triage")
        page.click("[data-testid=tab-pattern]")
        page.fill("[data-testid=pattern-request]", "ajuste")
        page.click("[data-testid=run-pattern]")
        page.click("[data-testid=open-in-editor]", timeout=15000)
        page.wait_for_selector("[data-testid=draft-notice]", timeout=30000)
        self.assertIn("sobre o padrão existente", page.inner_text("[data-testid=draft-notice]"))
        page.click("[data-testid=toggle-diff]")
        page.wait_for_selector("[data-testid=draft-diff] .monaco-diff-editor", timeout=15000)
        page.wait_for_selector("[data-testid=draft-diff] .line-insert, [data-testid=draft-diff] .char-insert",
                               timeout=15000)
        self.shot(page, "draft-diff")


if __name__ == "__main__":
    unittest.main()
