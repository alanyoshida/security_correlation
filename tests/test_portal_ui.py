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
import unittest
import urllib.request

from context.stores import config

WEB = "http://127.0.0.1:5173"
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
        expected = {"reader": ["Grafo", "Travessia", "Ontologia", "Editor", "Propostas", "Casos"],
                    "tester": ["Grafo", "Travessia", "Cypher", "Ontologia", "Editor", "Propostas", "Casos", "Agente"]}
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
                self.shot(page, f"proposals-{role}")
                page.goto(f"{WEB}/#cypher")
                self.assertEqual(page.locator("[data-testid=cypher-query]").count(), 0 if role == "reader" else 1)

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
        page.fill("[data-testid=traversal-network]", "")
        page.click("[data-testid=run-traversal]")
        page.wait_for_selector("text=O observável é ambíguo")
        self.assertEqual(page.locator("text=Escolher").count(), 2)

    # 7.4
    def test_cypher_and_ontology(self):
        page = self.login("tester")
        page.goto(f"{WEB}/#cypher")
        page.fill("[data-testid=cypher-query]", "MATCH (n:Workload) RETURN n.name AS name LIMIT 5")
        page.click("[data-testid=run-cypher]")
        page.wait_for_selector("text=linha(s) em")
        self.assertIn("5 linha(s)", page.inner_text("main"))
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
        self.shot(page, "ontology")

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
        page.click("text=adapters/snyk.yaml")
        self.assertIn("adapters change only through", page.inner_text("main"))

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


if __name__ == "__main__":
    unittest.main()
