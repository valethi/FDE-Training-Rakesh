"""Command line: run the server (stdio or http), seed the mock data, or hash an API key."""

from __future__ import annotations

import argparse
import dataclasses
import sys

import anyio

from claims_triage_mcp.config import ConfigError, Settings
from claims_triage_mcp.logging_setup import configure_logging, get_logger


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="claims-triage-mcp", description=__doc__)
    sub = parser.add_subparsers(dest="command")
    run = sub.add_parser("serve", help="Run the MCP server (default).")
    run.add_argument("--transport", choices=["stdio", "http"], help="Overrides CLAIMS_MCP_TRANSPORT.")
    sub.add_parser("seed", help="Create and seed the SQLite mock data if it is empty.")
    hk = sub.add_parser("hash-key", help="Print the SHA-256 hash of an API key for the keys file.")
    hk.add_argument("api_key")
    parser.add_argument("--transport", choices=["stdio", "http"], help=argparse.SUPPRESS)
    args = parser.parse_args(argv)

    if args.command == "hash-key":
        from claims_triage_mcp.security.auth import hash_key
        print(hash_key(args.api_key))
        return 0

    try:
        settings = Settings.from_env()
    except ConfigError as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        return 2
    if getattr(args, "transport", None):
        settings = dataclasses.replace(settings, transport=args.transport)
    configure_logging(settings.log_level)

    from claims_triage_mcp.server import build_server
    from claims_triage_mcp.state import build_state

    state = build_state(settings)
    if args.command == "seed":
        print(f"Mock data ready at {settings.db_path}")
        return 0

    server = build_server(state)
    log = get_logger()
    if settings.transport == "stdio":
        log.info("starting", extra={"fields": {"transport": "stdio", "user": settings.local_user}})
        anyio.run(server.run_stdio_async)
        return 0

    import uvicorn

    from claims_triage_mcp.http_app import build_http_app

    log.info("starting", extra={"fields": {"transport": "http", "host": settings.host, "port": settings.port}})
    uvicorn.run(build_http_app(server, state), host=settings.host, port=settings.port, log_level="warning",
                server_header=False)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
