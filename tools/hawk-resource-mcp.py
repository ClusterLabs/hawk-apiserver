"""Expose Hawk's sandbox resource and node operations over MCP stdio."""

import json
import os
import subprocess
from urllib.parse import urlencode

from mcp.server.fastmcp import FastMCP

mcp = FastMCP("Hawk sandbox")


def call(
    action: str,
    payload: str | dict | None = None,
    *,
    group: str = "resources",
    query: dict[str, str] | None = None,
) -> dict:
    url = os.environ["HAWK_URL"].rstrip("/")
    session = os.environ["HAWK_SESSION"]
    args = ["curl", "--silent", "--show-error", "--max-time", "60"]
    if connect_to := os.getenv("HAWK_CONNECT_TO"):
        args += ["--connect-to", connect_to]
    endpoint = f"{url}/api/mcp/v1/{group}/{action}"
    if query:
        endpoint += "?" + urlencode(query)
    if payload is not None:
        args += ["--data", json.dumps(payload)]
    result = subprocess.run(
        args + ["--header", "@-", "--write-out", "\n%{http_code}", endpoint],
        input=f"Cookie: hawk_go_session={session}\nContent-Type: application/json\nAccept: application/json\n",
        capture_output=True,
        text=True,
    )
    if result.returncode:
        raise RuntimeError(result.stderr.strip())
    body, _, status = result.stdout.rpartition("\n")
    if not status.startswith("2"):
        raise RuntimeError(f"Hawk returned HTTP {status}: {body.strip()}")
    return json.loads(body)


@mcp.tool()
def resource_start(resource_id: str) -> dict:
    """Request that Pacemaker start a resource."""
    return call("start", resource_id)


@mcp.tool()
def resource_stop(resource_id: str) -> dict:
    """Request that Pacemaker stop a resource."""
    return call("stop", resource_id)


@mcp.tool()
def resource_maintenance_on(resource_id: str) -> dict:
    """Put a resource into maintenance mode."""
    return call("maintenance-on", resource_id)


@mcp.tool()
def resource_maintenance_off(resource_id: str) -> dict:
    """Take a resource out of maintenance mode."""
    return call("maintenance-off", resource_id)


@mcp.tool()
def resource_promote(resource_id: str) -> dict:
    """Request promotion of a promotable clone."""
    return call("promote", resource_id)


@mcp.tool()
def resource_demote(resource_id: str) -> dict:
    """Request demotion of a promotable clone."""
    return call("demote", resource_id)


@mcp.tool()
def resource_migrate(resource_id: str, destination: str = "") -> dict:
    """Move a resource to a node, or away from its current node if destination is empty."""
    return call("migrate", {"ResourceID": resource_id, "Destination": destination})


@mcp.tool()
def resource_cleanup(resource_id: str, destination: str = "") -> dict:
    """Clear resource failure history on a node, or across all nodes if destination is empty."""
    return call("cleanup", {"ResourceID": resource_id, "Destination": destination})


@mcp.tool()
def resource_clear(resource_id: str) -> dict:
    """Clear placement constraints created by resource migration."""
    return call("clear", resource_id)


@mcp.tool()
def resource_status(resource_id: str | None = None) -> dict:
    """Show live status for all resources, or filter by an exact resource ID."""
    query = {"resource_id": resource_id} if resource_id is not None else None
    return call("status", query=query)


@mcp.tool()
def node_status(node: str | None = None) -> dict:
    """Show live status for all nodes, or filter by an exact node name."""
    query = {"node": node} if node is not None else None
    return call("status", group="nodes", query=query)


@mcp.tool()
def node_standby_on(node: str) -> dict:
    """Put the named node into standby."""
    return call("standby-on", node, group="nodes")


@mcp.tool()
def node_standby_off(node: str) -> dict:
    """Take the named node out of standby."""
    return call("standby-off", node, group="nodes")


@mcp.tool()
def node_maintenance_on(node: str) -> dict:
    """Put the named node into maintenance mode."""
    return call("maintenance-on", node, group="nodes")


@mcp.tool()
def node_maintenance_off(node: str) -> dict:
    """Take the named node out of maintenance mode."""
    return call("maintenance-off", node, group="nodes")


if __name__ == "__main__":
    mcp.run(transport="stdio")
