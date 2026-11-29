"""python -m incident: the incident MCP server.

  python -m incident                      stdio, started by an MCP client (Claude Code, Claude Desktop)
  python -m incident --http [--port N]    Streamable HTTP on 127.0.0.1 (default 8020), Keycloak token needed
  --proposal ID   (or INCIDENT_PROPOSAL)  proposal under trial whose data the tools see
  --workspace DIR (or PORTAL_WORKSPACE)   a copy of the project instead of this one
"""
import argparse
import os
import sys

import anyio

from discovery.workspace import Workspace
from incident.server import Settings, StartupError, configure_logging, run_stdio


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python -m incident", description=__doc__.splitlines()[0])
    parser.add_argument("--http", action="store_true", help="serve Streamable HTTP instead of stdio")
    parser.add_argument("--port", type=int, default=8020)
    parser.add_argument("--proposal", default=os.environ.get("INCIDENT_PROPOSAL") or None)
    parser.add_argument("--workspace", default=os.environ.get("PORTAL_WORKSPACE") or None)
    args = parser.parse_args(argv)
    configure_logging()
    try:
        settings = Settings(workspace=Workspace(args.workspace), proposal=args.proposal,
                            transport="http" if args.http else "stdio").prepare()
    except StartupError as error:
        print(f"incident: {error}", file=sys.stderr)
        return 2
    if args.http:
        import uvicorn
        from incident.http import app
        uvicorn.run(app(settings), host="127.0.0.1", port=args.port, log_level="warning")
    else:
        anyio.run(run_stdio, settings)
    return 0


if __name__ == "__main__":
    sys.exit(main())
