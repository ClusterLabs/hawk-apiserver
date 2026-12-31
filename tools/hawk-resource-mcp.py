"""Expose Hawk's sandbox resource and node operations over MCP stdio."""

import json
import os
import sys
from pathlib import Path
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
        data=json.dumps({k: v for k, v in payload.items() if v is not None} if isinstance(payload, dict) else payload) if payload is not None else None,
        connect_to=os.getenv("HAWK_CONNECT_TO"),
    )
    if not status.startswith("2"):
        raise RuntimeError(f"Hawk returned HTTP {status}: {body.strip()}")
    return json.loads(body)

@mcp.tool()
def do_resource_start(resource_id: str) -> dict:
    """Request resource start."""
    return call('start', resource_id)


@mcp.tool()
def do_resource_stop(resource_id: str) -> dict:
    """Request resource stop."""
    return call('stop', resource_id)


@mcp.tool()
def do_resource_maintenance_on(resource_id: str) -> dict:
    """Request resource maintenance-on."""
    return call('maintenance-on', resource_id)


@mcp.tool()
def do_resource_maintenance_off(resource_id: str) -> dict:
    """Request resource maintenance-off."""
    return call('maintenance-off', resource_id)


@mcp.tool()
def do_resource_promote(resource_id: str) -> dict:
    """Request resource promote."""
    return call('promote', resource_id)


@mcp.tool()
def do_resource_demote(resource_id: str) -> dict:
    """Request resource demote."""
    return call('demote', resource_id)


@mcp.tool()
def do_resource_clear(resource_id: str) -> dict:
    """Request resource clear."""
    return call('clear', resource_id)


@mcp.tool()
def do_resource_migrate(resource_id: str, destination: str = "") -> dict:
    """Request resource migrate, optionally on a specific node."""
    return call('migrate', {"ResourceID": resource_id, "Destination": destination})


@mcp.tool()
def do_resource_cleanup(resource_id: str, destination: str = "") -> dict:
    """Request resource cleanup, optionally on a specific node."""
    return call('cleanup', {"ResourceID": resource_id, "Destination": destination})


@mcp.tool()
def get_resource_status(resource_id: str | None = None) -> dict:
    """Read live resource status."""
    return call("status", query={"resource_id": resource_id} if resource_id is not None else None)


@mcp.tool()
def get_resource_constraint(resource_id: str) -> dict:
    """Read constraints for a resource."""
    return call("constraints", query={"resource_id": resource_id})


@mcp.tool()
def get_node_status(node: str | None = None) -> dict:
    """Read live node status."""
    return call("status", group="nodes", query={"node": node} if node is not None else None)


@mcp.tool()
def do_node_standby_on(node: str) -> dict:
    """Request node standby-on."""
    return call('standby-on', node, group="nodes")


@mcp.tool()
def do_node_standby_off(node: str) -> dict:
    """Request node standby-off."""
    return call('standby-off', node, group="nodes")


@mcp.tool()
def do_node_maintenance_on(node: str) -> dict:
    """Request node maintenance-on."""
    return call('maintenance-on', node, group="nodes")


@mcp.tool()
def do_node_maintenance_off(node: str) -> dict:
    """Request node maintenance-off."""
    return call('maintenance-off', node, group="nodes")


@mcp.tool()
def create_configure_location(id: str, resource_id: str, node: str, score: str) -> dict:
    """Create a location."""
    return call('location', {"id": id, "resource_id": resource_id, "node": node, "score": score}, group="configure")


@mcp.tool()
def create_configure_colocation(id: str, resource_id: str, with_resource_id: str, score: str) -> dict:
    """Create a colocation."""
    return call('colocation', {"id": id, "resource_id": resource_id, "with_resource_id": with_resource_id, "score": score}, group="configure")


@mcp.tool()
def create_configure_order(id: str, first_resource_id: str, then_resource_id: str, kind: str = "Mandatory") -> dict:
    """Create a order."""
    return call('order', {"id": id, "first_resource_id": first_resource_id, "then_resource_id": then_resource_id, "kind": kind}, group="configure")


@mcp.tool()
def create_configure_primitive(id: str, agent: str, params: dict[str, str] | None = None, meta: dict[str, str] | None = None, utilization: dict[str, str] | None = None, operations: list[dict] | None = None) -> dict:
    """Create a primitive."""
    return call('primitive', {"id": id, "agent": agent, "params": params, "meta": meta, "utilization": utilization, "operations": operations}, group="configure")


@mcp.tool()
def create_configure_clone(id: str, child_resource_id: str, meta: dict[str, str] | None = None) -> dict:
    """Create a clone."""
    return call('clone', {"id": id, "child_resource_id": child_resource_id, "meta": meta}, group="configure")


@mcp.tool()
def create_configure_group(id: str, resource_ids: list[str], meta: dict[str, str] | None = None) -> dict:
    """Create a group."""
    return call('group', {"id": id, "resource_ids": resource_ids, "meta": meta}, group="configure")


@mcp.tool()
def create_configure_tag(id: str, object_ids: list[str]) -> dict:
    """Create a tag."""
    return call('tag', {"id": id, "object_ids": object_ids}, group="configure")


@mcp.tool()
def create_configure_alert(id: str, path: str, attributes: dict[str, str] | None = None, meta: dict[str, str] | None = None, recipients: list[dict] | None = None) -> dict:
    """Create a alert."""
    return call('alert', {"id": id, "path": path, "attributes": attributes, "meta": meta, "recipients": recipients}, group="configure")


@mcp.tool()
def get_configure_location(id: str) -> dict:
    """Read a configured location."""
    return call("location/get", group="configure", query={"id": id})


@mcp.tool()
def get_configure_primitive(id: str) -> dict:
    """Read a configured primitive."""
    return call("primitive/get", group="configure", query={"id": id})


@mcp.tool()
def update_configure_location(id: str, resource_id: str, node: str, score: str) -> dict:
    """Update a location."""
    return call('location/update', {"id": id, "resource_id": resource_id, "node": node, "score": score}, group="configure")


@mcp.tool()
def update_configure_primitive(id: str, params: dict[str, str] | None = None, meta: dict[str, str] | None = None, utilization: dict[str, str] | None = None, operations: dict[str, dict[str, str]] | None = None) -> dict:
    """Update a primitive."""
    return call('primitive/update', {"id": id, "params": params, "meta": meta, "utilization": utilization, "operations": operations}, group="configure")


@mcp.tool()
def delete_configure_location(id: str) -> dict:
    """Delete a location."""
    return call('location/delete', {"id": id}, group="configure")


@mcp.tool()
def delete_configure_colocation(id: str) -> dict:
    """Delete a colocation."""
    return call('colocation/delete', {"id": id}, group="configure")


@mcp.tool()
def delete_configure_order(id: str) -> dict:
    """Delete a order."""
    return call('order/delete', {"id": id}, group="configure")


@mcp.tool()
def delete_configure_primitive(id: str) -> dict:
    """Delete a primitive."""
    return call('primitive/delete', {"id": id}, group="configure")


@mcp.tool()
def delete_configure_clone(id: str) -> dict:
    """Delete a clone."""
    return call('clone/delete', {"id": id}, group="configure")


@mcp.tool()
def delete_configure_group(id: str) -> dict:
    """Delete a group."""
    return call('group/delete', {"id": id}, group="configure")


@mcp.tool()
def delete_configure_tag(id: str) -> dict:
    """Delete a tag."""
    return call('tag/delete', {"id": id}, group="configure")


@mcp.tool()
def delete_configure_alert(id: str) -> dict:
    """Delete a alert."""
    return call('alert/delete', {"id": id}, group="configure")



@mcp.tool()
def create_configure_virtual_ip(id: str, ip: str, cidr_netmask: str | None = None, broadcast: str | None = None, nic: str | None = None) -> dict:
    """Create a Virtual IP resource in the live cluster.

    Equivalent to the Hawk UI wizard at Configuration -> Wizards -> Basic ->
    Virtual IP, or the direct link /cib/live/wizards/virtual-ip.

    Creates an IPaddr2 resource that Pacemaker may start immediately. Use an
    available cluster service IP, not a node's management address. Optional
    values use the same crmsh defaults as the web wizard.
    """
    return call('virtual-ip', {"id": id, "ip": ip, "cidr_netmask": cidr_netmask, "broadcast": broadcast, "nic": nic}, group="configure")


@mcp.tool()
def create_configure_email(id: str, email: str, subject: str = "") -> dict:
    """Create a live MailTo notification primitive and clone c-<id>.

    Equivalent to the Hawk UI wizard at Configuration -> Wizards -> Basic ->
    E-Mail, or the direct link /cib/live/wizards/mailto.

    Pacemaker may start the resource immediately. Returns primitive_id and
    clone_id so callers can inspect or remove both configured objects.
    """
    return call('email', {"id": id, "email": email, "subject": subject}, group="configure")


@mcp.tool()
def create_configure_mysql(id: str, test_table: str = "", install: bool = False) -> dict:
    """Create a MySQL/MariaDB Database resource in the live cluster.

    Equivalent to the Hawk UI wizard at Configuration -> Wizards -> Database ->
    MySQL/MariaDB Database, or the direct link /cib/live/wizards/database.

    Verifies before applying. Pacemaker may start the resource immediately.
    Set install to true to install database packages and disable the standalone
    MySQL service so the cluster can manage it. Other values use crmsh defaults.
    """
    return call('mysql', {"id": id, "test_table": test_table, "install": install}, group="configure")


@mcp.tool()
def create_configure_db2(id: str, ip: str, device: str, instance: str = "", virtual_ip_id: str = "", filesystem_id: str = "", cidr_netmask: str = "", nic: str = "", directory: str = "", fstype: str = "", options: str = "") -> dict:
    """Create an IBM DB2 database, service IP, filesystem and stopped group g-<id>.

    Equivalent to the Hawk UI wizard at Configuration -> Wizards -> Database ->
    IBM DB2 Database, or the direct link /cib/live/wizards/db2.

    Verifies before applying. Omitted optional fields use the installed crmsh
    defaults, including db2inst1, db2-virtual-ip, db2-fs, /db2/db2inst1 and xfs.
    Use an available service IP and an existing filesystem device. This configures
    the resources; it does not install DB2 or format the device.
    """
    return call('db2', {"id": id, "ip": ip, "device": device, "instance": instance,
                        "virtual_ip_id": virtual_ip_id, "filesystem_id": filesystem_id,
                        "cidr_netmask": cidr_netmask, "nic": nic, "directory": directory,
                        "fstype": fstype, "options": options}, group="configure")


@mcp.tool()
def create_configure_oracle(id: str, sid: str = "", listener: str = "", home: str = "", user: str = "") -> dict:
    """Create an Oracle Database resource and its listener lsn-<id>.

    Equivalent to the Hawk UI wizard at Configuration -> Wizards -> Database ->
    Oracle Database, or the direct link /cib/live/wizards/oracle.

    Verifies before applying and creates ordering and colocation constraints for
    the database and listener. Pacemaker may start the resources immediately.
    Omitted settings use the installed crmsh defaults, including OracleDB,
    LISTENER, /srv/oracledb and oracle. This configures cluster resources;
    it does not install Oracle or create the database itself.
    """
    return call('oracle', {"id": id, "sid": sid, "listener": listener,
                           "home": home, "user": user}, group="configure")


@mcp.tool()
def do_verify_health_and_configuration() -> dict:
    """Collect information and check cluster health without changing configuration.

    Equivalent to the Hawk UI wizard at Configuration -> Wizards -> Basic ->
    Verify health and configuration, or the direct link /cib/live/wizards/health.

    Returns completed actions and the report in output. A successful operation
    means the checks executed; the report may still contain cluster warnings.
    """
    return call('verify-health-and-configuration', {}, group="operations")


if __name__ == "__main__":
    mcp.run(transport="stdio")
