"""Expose Hawk's sandbox cluster operations over MCP stdio."""

import json
import os
import sys
from pathlib import Path
from typing_extensions import NotRequired, TypedDict
from urllib.parse import urlencode

from mcp.server.fastmcp import FastMCP

# Direct script execution puts tools/ on sys.path. Load the shared helper
# relative to this file so launching from another working directory still works.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from internal.utils.curl import request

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
    endpoint = f"{url}/api/mcp/v1/{group}/{action}"
    if query:
        endpoint += "?" + urlencode(query)
    body, status = request(
        endpoint,
        {
            "Cookie": f"hawk_go_session={session}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        data=json.dumps(payload) if payload is not None else None,
        connect_to=os.getenv("HAWK_CONNECT_TO"),
    )
    if not status.startswith("2"):
        raise RuntimeError(f"Hawk returned HTTP {status}: {body.strip()}")
    return json.loads(body)


@mcp.tool()
def do_resource_start(resource_id: str) -> dict:
    """Request that Pacemaker start a resource."""
    return call("start", resource_id)


@mcp.tool()
def do_resource_stop(resource_id: str) -> dict:
    """Request that Pacemaker stop a resource."""
    return call("stop", resource_id)


@mcp.tool()
def do_resource_maintenance_on(resource_id: str) -> dict:
    """Put a resource into maintenance mode."""
    return call("maintenance-on", resource_id)


@mcp.tool()
def do_resource_maintenance_off(resource_id: str) -> dict:
    """Take a resource out of maintenance mode."""
    return call("maintenance-off", resource_id)


@mcp.tool()
def do_resource_promote(resource_id: str) -> dict:
    """Request promotion of a promotable clone."""
    return call("promote", resource_id)


@mcp.tool()
def do_resource_demote(resource_id: str) -> dict:
    """Request demotion of a promotable clone."""
    return call("demote", resource_id)


@mcp.tool()
def do_resource_migrate(resource_id: str, destination: str = "") -> dict:
    """Move a resource to a node, or away from its current node if destination is empty."""
    return call("migrate", {"ResourceID": resource_id, "Destination": destination})


@mcp.tool()
def do_resource_cleanup(resource_id: str, destination: str = "") -> dict:
    """Clear resource failure history on a node, or across all nodes if destination is empty."""
    return call("cleanup", {"ResourceID": resource_id, "Destination": destination})


@mcp.tool()
def do_resource_clear(resource_id: str) -> dict:
    """Clear placement constraints created by resource migration."""
    return call("clear", resource_id)


@mcp.tool()
def get_resource_status(resource_id: str | None = None) -> dict:
    """Show live status for all resources, or filter by an exact resource ID."""
    query = {"resource_id": resource_id} if resource_id is not None else None
    return call("status", query=query)


@mcp.tool()
def get_resource_constraint(resource_id: str) -> dict:
    """Show the placement constraints and dependencies for the named resource."""
    return call("constraints", query={"resource_id": resource_id})


@mcp.tool()
def get_node_status(node: str | None = None) -> dict:
    """Show live status for all nodes, or filter by an exact node name."""
    query = {"node": node} if node is not None else None
    return call("status", group="nodes", query=query)


@mcp.tool()
def do_node_standby_on(node: str) -> dict:
    """Put the named node into standby."""
    return call("standby-on", node, group="nodes")


@mcp.tool()
def do_node_standby_off(node: str) -> dict:
    """Take the named node out of standby."""
    return call("standby-off", node, group="nodes")


@mcp.tool()
def do_node_maintenance_on(node: str) -> dict:
    """Put the named node into maintenance mode."""
    return call("maintenance-on", node, group="nodes")


@mcp.tool()
def do_node_maintenance_off(node: str) -> dict:
    """Take the named node out of maintenance mode."""
    return call("maintenance-off", node, group="nodes")


@mcp.tool()
def create_configure_location(id: str, resource_id: str, node: str, score: str) -> dict:
    """Create a location constraint with a placement score. Use an integer or ±INFINITY."""
    return call(
        "location",
        {"id": id, "resource_id": resource_id, "node": node, "score": score},
        group="configure",
    )


@mcp.tool()
def get_configure_location(id: str) -> dict:
    """Return the current location constraint by its configuration ID."""
    return call("location/get", group="configure", query={"id": id})


@mcp.tool()
def update_configure_location(id: str, resource_id: str, node: str, score: str) -> dict:
    """Update an existing single-node location constraint by its configuration ID."""
    return call(
        "location/update",
        {"id": id, "resource_id": resource_id, "node": node, "score": score},
        group="configure",
    )


@mcp.tool()
def create_configure_colocation(
    id: str, resource_id: str, with_resource_id: str, score: str
) -> dict:
    """Place a resource with or apart from another. Use an integer or ±INFINITY."""
    return call(
        "colocation",
        {"id": id, "resource_id": resource_id, "with_resource_id": with_resource_id, "score": score},
        group="configure",
    )


@mcp.tool()
def create_configure_order(
    id: str, first_resource_id: str, then_resource_id: str, kind: str = "Mandatory"
) -> dict:
    """Order resource starts. Kind is Mandatory, Optional, or Serialize."""
    return call(
        "order",
        {"id": id, "first_resource_id": first_resource_id, "then_resource_id": then_resource_id, "kind": kind},
        group="configure",
    )


class AgentOperation(TypedDict):
    name: str
    attributes: dict[str, str]


class AlertRecipient(TypedDict):
    value: str
    attributes: NotRequired[dict[str, str]]
    meta: NotRequired[dict[str, str]]


@mcp.tool()
def create_configure_primitive(
    id: str,
    agent: str,
    params: dict[str, str] | None = None,
    meta: dict[str, str] | None = None,
    utilization: dict[str, str] | None = None,
    operations: list[AgentOperation] | None = None,
) -> dict:
    """Create a primitive from an installed agent such as ocf:pacemaker:Dummy."""
    return call(
        "primitive",
        {"id": id, "agent": agent, "params": params, "meta": meta,
         "utilization": utilization, "operations": operations},
        group="configure",
    )


@mcp.tool()
def get_configure_primitive(id: str) -> dict:
    """Read the configured primitive and its operation IDs."""
    return call("primitive/get", group="configure", query={"id": id})


@mcp.tool()
def update_configure_primitive(
    id: str,
    params: dict[str, str] | None = None,
    meta: dict[str, str] | None = None,
    utilization: dict[str, str] | None = None,
    operations: dict[str, dict[str, str]] | None = None,
) -> dict:
    """Merge changes into an existing primitive. Key operation changes by operation ID."""
    return call(
        "primitive/update",
        {"id": id, "params": params, "meta": meta,
         "utilization": utilization, "operations": operations},
        group="configure",
    )


@mcp.tool()
def create_configure_clone(
    id: str, child_resource_id: str, meta: dict[str, str] | None = None
) -> dict:
    """Create a clone from an existing primitive or group. Set promotable in meta when needed."""
    return call(
        "clone",
        {"id": id, "child_resource_id": child_resource_id, "meta": meta},
        group="configure",
    )


@mcp.tool()
def create_configure_group(
    id: str, resource_ids: list[str], meta: dict[str, str] | None = None
) -> dict:
    """Group existing resources in the supplied start order."""
    return call(
        "group",
        {"id": id, "resource_ids": resource_ids, "meta": meta},
        group="configure",
    )


@mcp.tool()
def create_configure_tag(id: str, object_ids: list[str]) -> dict:
    """Create a tag referring to existing CIB objects."""
    return call("tag", {"id": id, "object_ids": object_ids}, group="configure")


@mcp.tool()
def create_configure_alert(
    id: str,
    path: str,
    attributes: dict[str, str] | None = None,
    meta: dict[str, str] | None = None,
    recipients: list[AlertRecipient] | None = None,
) -> dict:
    """Register an existing executable alert agent by absolute path."""
    return call(
        "alert",
        {"id": id, "path": path, "attributes": attributes,
         "meta": meta, "recipients": recipients},
        group="configure",
    )


@mcp.tool()
def delete_configure_location(id: str) -> dict:
    """Delete an existing location constraint by configuration ID."""
    return call("location/delete", {"id": id}, group="configure")


@mcp.tool()
def delete_configure_colocation(id: str) -> dict:
    """Delete an existing colocation constraint by configuration ID."""
    return call("colocation/delete", {"id": id}, group="configure")


@mcp.tool()
def delete_configure_order(id: str) -> dict:
    """Delete an existing order constraint by configuration ID."""
    return call("order/delete", {"id": id}, group="configure")


@mcp.tool()
def delete_configure_primitive(id: str) -> dict:
    """Delete a primitive by configuration ID, stopping it first if running."""
    return call("primitive/delete", {"id": id}, group="configure")


@mcp.tool()
def delete_configure_clone(id: str) -> dict:
    """Delete an existing clone by configuration ID."""
    return call("clone/delete", {"id": id}, group="configure")


@mcp.tool()
def delete_configure_group(id: str) -> dict:
    """Delete an existing group by configuration ID."""
    return call("group/delete", {"id": id}, group="configure")


@mcp.tool()
def delete_configure_tag(id: str) -> dict:
    """Delete an existing tag by configuration ID."""
    return call("tag/delete", {"id": id}, group="configure")


@mcp.tool()
def delete_configure_alert(id: str) -> dict:
    """Delete an existing alert by configuration ID."""
    return call("alert/delete", {"id": id}, group="configure")



if __name__ == "__main__":
    mcp.run(transport="stdio")
