"""Ontology portal API (openspec/changes/ontology-portal).

The only door to the data for the browser (design P1): endpoints check the input
and the role, call the existing functions of context/, discovery/ and cogl, write
the audit record and answer JSON.

Run (create_app is a factory, so importing this module opens no connection):
  .venv/bin/uvicorn --factory portal.api.app:create_app --host 127.0.0.1 --port 8010
"""
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware

from context.stores import Facts, Graph, config
from discovery import decision
from discovery.workspace import Workspace
from discovery import edit
from portal.api import agent, assistants, attack_paths, computations, crown_jewel_suggestions, cypher_assistant, investigate, observed_access, cases as case_routes, editor, \
    graph as graph_routes, lsp, proposals as proposal_routes
from portal.api.audit import Audit
from portal.api.jobs import ElasticJobStore, Jobs
from portal.api.results import ElasticResults
from portal.api.auth import KeySource, Person, Settings, Verifier, authenticate

WEB_ORIGIN = "http://127.0.0.1:5173"
BOLT_URI = "bolt://127.0.0.1:7687"


class LazyDriver:
    """The official neo4j driver, opened on first use (only the free Cypher endpoint needs it)."""

    def __init__(self, uri=BOLT_URI):
        self.uri = uri
        self.driver = None

    def __call__(self):
        if self.driver is None:
            import neo4j
            c = config()
            self.driver = neo4j.GraphDatabase.driver(self.uri, auth=(c.get("NEO4J_USER", "neo4j"),
                                                                     c.get("NEO4J_PASSWORD", "")),
                                                     notifications_min_severity="OFF")
        return self.driver

    def close(self):
        if self.driver is not None:
            self.driver.close()
            self.driver = None


def create_app(settings=None, keys=None, audit=None, new_graph=Graph, new_facts=Facts, workspace=None,
               results=None, jobs=None, agent_settings=agent.settings, agent_client=agent.default_client,
               investigations=None, watcher=None, watch=None):
    """The API. Tests pass their own key source, stores and workspace (a copy of the project).

    watch: run the background computations watcher (a thread). By default only when the settings come
    from the environment (the real portal); tests call app.state.computations.check() themselves.
    """
    watch = settings is None if watch is None else watch
    settings = settings or Settings.from_env()

    @asynccontextmanager
    async def lifespan(app):
        if watch:
            app.state.computations.watch()
        yield
        app.state.computations.stop()
        app.state.neo4j.close()

    app = FastAPI(title="Ontology portal API", version="0.1.0", docs_url="/api/openapi",
                  openapi_url="/api/openapi.json", redoc_url=None, lifespan=lifespan)
    app.add_middleware(CORSMiddleware, allow_origins=[WEB_ORIGIN], allow_credentials=False,
                       allow_methods=["GET", "POST", "PUT", "DELETE"], allow_headers=["Authorization", "Content-Type"])
    app.state.settings = settings
    app.state.verifier = Verifier(settings, keys or KeySource(settings.jwks_url))
    app.state.audit = audit or Audit()
    app.state.new_graph, app.state.new_facts = new_graph, new_facts
    app.state.graph, app.state.facts = new_graph(), new_facts()
    app.state.neo4j = LazyDriver()
    # PORTAL_WORKSPACE points the API at a copy of the project (the sandbox of the end-to-end walkthrough).
    app.state.workspace = workspace or Workspace(os.environ.get("PORTAL_WORKSPACE") or None)
    # PORTAL_TESTS_INDEX keeps the test results of a sandbox apart from the real ones.
    app.state.results = results or ElasticResults(index=os.environ.get("PORTAL_TESTS_INDEX") or "portal-tests")
    app.state.jobs = jobs or Jobs(ElasticJobStore(), refusals=(decision.Refusal, ValueError))
    app.state.computations = watcher or computations.Watcher(
        app.state.jobs, app.state.workspace, new_graph, new_facts, interval=computations.interval_from_env())
    app.include_router(graph_routes.router)
    app.include_router(proposal_routes.router)
    app.include_router(case_routes.router)
    app.include_router(agent.router)
    app.include_router(assistants.router)
    app.include_router(attack_paths.router)
    app.include_router(crown_jewel_suggestions.router)
    app.include_router(computations.router)
    app.include_router(investigate.router)
    app.include_router(editor.router)
    app.include_router(observed_access.router)
    app.include_router(cypher_assistant.router)
    app.include_router(lsp.router)
    app.state.lsp_sessions, app.state.lsp_idle_seconds = lsp.Sessions(), lsp.IDLE_SECONDS
    site = Path(__file__).resolve().parents[2] / "cogl" / "site"
    if site.is_dir():
        app.mount(lsp.DOCS_PATH, StaticFiles(directory=site, html=True), name="cogl-docs")
    else:
        @app.get(lsp.DOCS_PATH + "/{rest:path}")
        def docs_not_built(rest: str = ""):
            raise HTTPException(404, "the COGL docs site is not built: .venv/bin/mkdocs build -f cogl/mkdocs.yml")
    app.state.ontology_for = lambda proposal: edit.materialize(app.state.workspace, proposal)
    app.state.agent_settings, app.state.agent_client = agent_settings, agent_client
    app.state.investigations = investigations  # sessions of the investigation agent; created on first use

    @app.get("/api/health")
    def health():
        """Liveness of the API process. Needs no token."""
        return {"status": "ok"}

    @app.get("/api/me")
    def me(person: Person = Depends(authenticate)):
        """Who the token says the caller is, with the effective portal role."""
        return {"username": person.username, "name": person.name, "email": person.email,
                "role": person.role, "roles": sorted(person.roles)}

    return app
