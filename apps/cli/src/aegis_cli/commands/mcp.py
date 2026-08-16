"""Aegis MCP Server Command."""

import argparse
import os
import sys

from aegis_mcp.server import create_mcp_server


def run_mcp(host: str | None = None, port: int | None = None, stdio: bool = False) -> None:
    """Run the Aegis Read-Only MCP 2026-07-28 Server."""
    server = create_mcp_server()
    if stdio:
        print("Starting Aegis MCP Server in stdio mode...", file=sys.stderr)
        server.run()
    else:
        mcp_host = host or os.getenv("MCP_HOST", "0.0.0.0")
        mcp_port = port or int(os.getenv("MCP_PORT", "8001"))
        print(f"Starting Aegis MCP Server on http://{mcp_host}:{mcp_port}/mcp ...")
        # In current MCP SDK v2, server.run() defaults to stdio or configured transport
        server.run()


def main(args: argparse.Namespace) -> None:
    """CLI entrypoint for mcp."""
    run_mcp(
        host=getattr(args, "host", None),
        port=getattr(args, "port", None),
        stdio=getattr(args, "stdio", False),
    )
