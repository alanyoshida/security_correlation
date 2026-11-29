"""Ontology portal API (openspec/changes/ontology-portal).

The only door to the data for the browser (design P1): endpoints check the input
and the role, call the existing functions of context/, discovery/ and cogl, write
the audit record and answer JSON.

Run:
  .venv/bin/uvicorn portal.api.app:app --host 127.0.0.1 --port 8010
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

WEB_ORIGIN = "http://127.0.0.1:5173"

app = FastAPI(title="Ontology portal API", version="0.1.0", docs_url="/api/openapi", openapi_url="/api/openapi.json",
              redoc_url=None)
app.add_middleware(CORSMiddleware, allow_origins=[WEB_ORIGIN], allow_credentials=False,
                   allow_methods=["GET", "POST", "PUT", "DELETE"], allow_headers=["Authorization", "Content-Type"])


@app.get("/api/health")
def health():
    """Liveness of the API process. Needs no token."""
    return {"status": "ok"}
