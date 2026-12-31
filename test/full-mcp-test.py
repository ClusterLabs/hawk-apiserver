#!/usr/bin/env python3
"""Smoke-test resource operations and configurations through Hawk MCP."""

import argparse
import ipaddress
import json
import os
import subprocess
import sys
import time
from collections.abc import Callable
from contextlib import asynccontextmanager
from datetime import timedelta
from functools import partial
from http.cookies import SimpleCookie
from importlib.util import find_spec
from pathlib import Path
from socket import gethostname
from tempfile import TemporaryFile
from typing import Any
from urllib.parse import urlsplit
from xml.etree import ElementTree

if __name__ == "__main__" and find_spec("mcp") is None:
    venv = Path(__file__).resolve().parents[1] / ".venv"
    python = venv / "bin" / "python"
    if Path(sys.prefix).resolve() != venv and os.access(python, os.X_OK):
        os.execv(python, [str(python), __file__, *sys.argv[1:]])
    raise SystemExit("Install the MCP dependencies in the project .venv using tools/requirements-mcp.txt.")

from anyio.from_thread import start_blocking_portal
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.types import CallToolResult, TextContent


def hawk_session(url: str, certificate: str, password: str, connect_to: str | None) -> str:
    endpoint = url.rstrip("/") + "/login.json"
    curl = ["curl", "--silent", "--show-error", "--fail", "--cacert", certificate]
    if connect_to:
        curl.extend(["--connect-to", connect_to])

    ready = subprocess.run(
        curl + ["--max-time", "5", "--output", "/dev/null", "--write-out", "%{http_code}", "--", url.rstrip("/") + "/login"],
        capture_output=True,
        text=True,
    )
    if ready.returncode != 0 or ready.stdout != "200":
        detail = ready.stderr.strip() or f"HTTP {ready.stdout}"
        raise SystemExit(f"Hawk API server is not ready at {url}: {detail}")

    # Use the same Hawk account as the browser functional tests.
    credentials = {"session": {"username": "hacluster", "password": password}}
    response = subprocess.run(
        curl + [
            "--retry", "10", "--retry-connrefused", "--max-time", "5",
            "--dump-header", "-", "--output", "/dev/null",
            "--header", "Content-Type: application/json", "--data", "@-",
            "--", endpoint,
        ],
        input=json.dumps(credentials),
        capture_output=True,
        text=True,
    )
    if response.returncode != 0:
        detail = response.stderr.strip() or f"curl exited with status {response.returncode}"
        raise RuntimeError(f"Hawk login failed: {detail}")
    for line in response.stdout.splitlines():
        header, _, value = line.partition(":")
        if header.lower() == "set-cookie":
            cookie = SimpleCookie(value.strip())
            if "hawk_go_session" in cookie:
                return cookie["hawk_go_session"].value
    raise RuntimeError("Hawk login did not return a session cookie")


ToolCaller = Callable[[str, dict[str, Any]], CallToolResult]


def tool_response(invoke: ToolCaller, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    result = invoke(name, arguments)
    if result.isError:
        raise RuntimeError(f"{name} failed: {result.content}")
    response = result.structuredContent
    if response is None and len(result.content) == 1 and isinstance(result.content[0], TextContent):
        response = json.loads(result.content[0].text)
    if not isinstance(response, dict) or ("id" in arguments and response.get("id") != arguments["id"]):
        raise RuntimeError(f"{name} returned an unexpected response")
    return response


def call_tool(invoke: ToolCaller, name: str, arguments: dict[str, Any]) -> None:
    response = tool_response(invoke, name, arguments)
    if response.get("status") != "ok":
        raise RuntimeError(f"{name} returned an unexpected status")


def cluster_status() -> ElementTree.Element:
    status = subprocess.run(
        ["crm", "status", "--as-xml"],
        capture_output=True,
        check=True,
        timeout=10,
    )
    root = ElementTree.fromstring(status.stdout)
    if root.tag != "crm_mon":
        raise RuntimeError(f"Unexpected cluster status XML root: {root.tag}")
    return root


def resource_exists(resource_id: str) -> bool:
    return any(resource.get("id") == resource_id for resource in cluster_status().findall("./resources//resource"))


def online_node() -> str:
    for node in cluster_status().findall("./nodes/node[@online='true']"):
        if name := node.get("name"):
            return name
    raise RuntimeError("The test requires one online cluster node")


def wait_for_resource(resource_id: str, present: bool) -> None:
    for _ in range(20):
        exists = resource_exists(resource_id)
        if exists == present:
            return
        time.sleep(1)
    expected = "present" if present else "absent"
    raise RuntimeError(f"Expected {resource_id} to be {expected} in crm status --as-xml")


def print_pass(message: str) -> None:
    marker = "\033[32mPASS\033[0m" if sys.stdout.isatty() else "PASS"
    print(f"{marker}: {message}", flush=True)


def test_create_primitive(invoke: ToolCaller, resource_id: str) -> None:
    call_tool(invoke, "create_configure_primitive", {
        "id": resource_id,
        "agent": "ocf:pacemaker:Dummy",
    })


def test_check_primitive_created(resource_id: str) -> None:
    wait_for_resource(resource_id, present=True)
    print_pass(f"create_configure_primitive: Created primitive {resource_id} and verified it in cluster status.")


def test_delete_primitive(invoke: ToolCaller, resource_id: str) -> None:
    call_tool(invoke, "delete_configure_primitive", {"id": resource_id})


def test_check_primitive_deleted(resource_id: str) -> None:
    wait_for_resource(resource_id, present=False)
    print_pass(f"delete_configure_primitive: Deleted primitive {resource_id} and verified it is gone.")


def check_location(invoke: ToolCaller, location: dict[str, str]) -> None:
    actual = tool_response(invoke, "get_configure_location", {"id": location["id"]})
    for field, value in location.items():
        if actual.get(field) != value:
            raise RuntimeError(f"Location {location['id']} returned {field}={actual.get(field)!r}, expected {value!r}")


def test_create_location(invoke: ToolCaller, location: dict[str, str]) -> None:
    call_tool(invoke, "create_configure_location", location)
    check_location(invoke, location)
    print_pass(f"create_configure_location: Created location {location['id']} on {location['node']} with score {location['score']}.")


def test_update_location(invoke: ToolCaller, location: dict[str, str]) -> None:
    call_tool(invoke, "update_configure_location", location)
    check_location(invoke, location)
    print_pass(f"update_configure_location: Updated location {location['id']} to score {location['score']}.")


def check_location_deleted(invoke: ToolCaller, location_id: str) -> None:
    result = invoke("get_configure_location", {"id": location_id})
    if not result.isError or not any(
        isinstance(item, TextContent) and "Hawk returned HTTP 404:" in item.text
        for item in result.content
    ):
        raise RuntimeError(f"Expected location {location_id} to return HTTP 404")


def test_delete_location(invoke: ToolCaller, location_id: str) -> None:
    call_tool(invoke, "delete_configure_location", {"id": location_id})
    check_location_deleted(invoke, location_id)
    print_pass(f"delete_configure_location: Deleted location {location_id} and verified it is gone.")


def test_update_primitive(invoke: ToolCaller, resource_id: str) -> None:
    changes = {"resource-stickiness": "50"}
    call_tool(invoke, "update_configure_primitive", {"id": resource_id, "meta": changes})
    primitive = tool_response(invoke, "get_configure_primitive", {"id": resource_id})
    score = primitive.get("meta", {}).get("resource-stickiness")
    if score != changes["resource-stickiness"] or primitive.get("agent") != "ocf:pacemaker:Dummy":
        raise RuntimeError(f"Primitive {resource_id} did not retain its agent and apply resource-stickiness")
    print_pass(f"update_configure_primitive: Updated {resource_id} resource-stickiness to {score}.")


def test_check_remaining_location_deleted(invoke: ToolCaller, location_id: str) -> None:
    check_location_deleted(invoke, location_id)
    print_pass(f"get_configure_location: Verified the remaining location {location_id} was removed with the primitive.")


def test_create_configure_virtual_ip(invoke: ToolCaller, virtual_ip: str) -> None:
    """Create and verify the Virtual IP wizard resource."""
    address = ipaddress.ip_interface(virtual_ip)
    params = {"id": "mcp-vip", "ip": str(address.ip),
              "cidr_netmask": str(address.network.prefixlen)}
    call_tool(invoke, "create_configure_virtual_ip", params)
    wait_for_resource(params["id"], present=True)
    primitive = tool_response(invoke, "get_configure_primitive", {"id": params["id"]})
    if primitive.get("agent") != "ocf:heartbeat:IPaddr2":
        raise RuntimeError("Virtual IP wizard did not create an IPaddr2 resource")
    actual = primitive.get("params", {})
    if actual.get("ip") != params["ip"] or actual.get("cidr_netmask") != params["cidr_netmask"]:
        raise RuntimeError("Virtual IP wizard did not save the requested address and netmask")
    print_pass(f"create_configure_virtual_ip: Created {params['id']} with {virtual_ip} and verified its configuration.")


def test_cleanup_wizard_virtual_ip(invoke: ToolCaller) -> None:
    """Delete the wizard's IPaddr2 primitive through the existing MCP tool."""
    test_delete_primitive(invoke, "mcp-vip")
    wait_for_resource("mcp-vip", present=False)
    result = invoke("get_configure_primitive", {"id": "mcp-vip"})
    if not result.isError or not any(
        isinstance(item, TextContent) and "Hawk returned HTTP 404:" in item.text
        for item in result.content
    ):
        raise RuntimeError("Expected the deleted Virtual IP primitive to return HTTP 404")
    print_pass("delete_configure_primitive: Removed mcp-vip and verified its configuration is gone.")


def test_do_verify_health_and_configuration(invoke: ToolCaller) -> None:
    """Check execution success, independently of cluster-health warnings."""
    response = tool_response(invoke, "do_verify_health_and_configuration", {})
    if response.get("status") != "ok" or response.get("errors"):
        raise RuntimeError("Health and configuration check did not complete successfully")
    actions = response.get("actions", [])
    expected = ["Collect information", "Run cluster health check", "Report cluster state"]
    if [action.get("shortdesc") for action in actions] != expected:
        raise RuntimeError("Health check did not return all three expected actions")
    for action in actions:
        rc = action.get("rc")
        successful = rc if isinstance(rc, bool) else isinstance(rc, int) and rc == 0
        if not successful or action.get("error"):
            raise RuntimeError(f"Health action did not complete: {action.get('shortdesc')}")
    if not isinstance(response.get("output"), str) or not response["output"].strip():
        raise RuntimeError("Health check did not return a report")
    print_pass("do_verify_health_and_configuration: All three actions completed and returned a report.")


def test_create_configure_email(invoke: ToolCaller) -> None:
    arguments = {"id": "mcp-email", "email": "mail1@suse.de", "subject": "Subject1"}
    response = tool_response(invoke, "create_configure_email", arguments)
    if (response.get("status") != "ok" or response.get("primitive_id") != "mcp-email"
            or response.get("clone_id") != "c-mcp-email"):
        raise RuntimeError("Email creation did not return the expected primitive and clone IDs")
    primitive = tool_response(invoke, "get_configure_primitive", {"id": "mcp-email"})
    if primitive.get("agent") != "ocf:heartbeat:MailTo" or primitive.get("params", {}).get("email") != arguments["email"] or primitive.get("params", {}).get("subject") != arguments["subject"]:
        raise RuntimeError("Email primitive did not retain its agent, email and subject")
    configuration = subprocess.run(["cibadmin", "--query"], capture_output=True, check=True, timeout=10)
    root = ElementTree.fromstring(configuration.stdout)
    if root.find('./configuration/resources/clone[@id="c-mcp-email"]/primitive[@id="mcp-email"]') is None:
        raise RuntimeError("Email primitive was not created inside c-mcp-email")
    print_pass("create_configure_email: Created mcp-email and c-mcp-email and verified their configuration.")


def stop_and_delete_resource(invoke: ToolCaller, resource_id: str, kind: str) -> None:
    result = invoke("do_resource_stop", {"resource_id": resource_id})
    if result.isError:
        raise RuntimeError(f"Could not stop {resource_id}: {result.content}")
    # Stopping is asynchronous. Retry only the explicit running-resource response.
    for _ in range(20):
        result = invoke(f"delete_configure_{kind}", {"id": resource_id})
        if not result.isError:
            if tool_response(lambda *_: result, f"delete_configure_{kind}", {"id": resource_id}).get("status") != "ok":
                raise RuntimeError(f"Deletion of {resource_id} returned an unexpected status")
            return
        if not any(isinstance(item, TextContent) and "Hawk returned HTTP 409:" in item.text for item in result.content):
            raise RuntimeError(f"Could not delete {resource_id}: {result.content}")
        time.sleep(1)
    raise RuntimeError(f"Resource {resource_id} did not stop before deletion")


def test_cleanup_configure_email(invoke: ToolCaller) -> None:
    stop_and_delete_resource(invoke, "c-mcp-email", "clone")
    stop_and_delete_resource(invoke, "mcp-email", "primitive")
    wait_for_resource("mcp-email", present=False)
    configuration = subprocess.run(["cibadmin", "--query"], capture_output=True, check=True, timeout=10)
    root = ElementTree.fromstring(configuration.stdout)
    if (root.find('.//clone[@id="c-mcp-email"]') is not None
            or root.find('.//primitive[@id="mcp-email"]') is not None):
        raise RuntimeError("Email cleanup left its primitive or clone configured")
    print_pass("delete_configure_clone/primitive: Removed c-mcp-email and mcp-email and verified both are gone.")


def test_create_configure_mysql(invoke: ToolCaller) -> None:
    arguments = {"id": "mcp-mysql", "test_table": "table1", "install": False}
    call_tool(invoke, "create_configure_mysql", arguments)
    wait_for_resource("mcp-mysql", present=True)
    primitive = tool_response(invoke, "get_configure_primitive", {"id": "mcp-mysql"})
    if (primitive.get("agent") != "ocf:heartbeat:mysql"
            or primitive.get("params", {}).get("test_table") != arguments["test_table"]):
        raise RuntimeError("MySQL/MariaDB primitive did not retain its agent and test table")
    print_pass("create_configure_mysql: Created mcp-mysql and verified its configuration.")


def test_cleanup_configure_mysql(invoke: ToolCaller) -> None:
    stop_and_delete_resource(invoke, "mcp-mysql", "primitive")
    wait_for_resource("mcp-mysql", present=False)
    result = invoke("get_configure_primitive", {"id": "mcp-mysql"})
    if not result.isError or not any(
        isinstance(item, TextContent) and "Hawk returned HTTP 404:" in item.text
        for item in result.content
    ):
        raise RuntimeError("Expected the deleted MySQL/MariaDB primitive to return HTTP 404")
    print_pass("delete_configure_primitive: Removed mcp-mysql and verified its configuration is gone.")


def test_create_configure_db2(invoke: ToolCaller) -> None:
    arguments = {"id": "mcp-db2", "ip": "192.0.2.10", "device": "/dev/null", "options": "rw"}
    call_tool(invoke, "create_configure_db2", arguments)
    database = tool_response(invoke, "get_configure_primitive", {"id": "mcp-db2"})
    if (database.get("agent") != "ocf:heartbeat:db2"
            or database.get("params", {}).get("instance") != "db2inst1"):
        raise RuntimeError("DB2 primitive did not retain its agent and default instance")
    virtual_ip = tool_response(invoke, "get_configure_primitive", {"id": "db2-virtual-ip"})
    if (virtual_ip.get("agent") != "ocf:heartbeat:IPaddr2"
            or virtual_ip.get("params", {}).get("ip") != arguments["ip"]):
        raise RuntimeError("DB2 service IP did not retain its agent and address")
    filesystem = tool_response(invoke, "get_configure_primitive", {"id": "db2-fs"})
    expected = {"device": "/dev/null", "directory": "/db2/db2inst1", "fstype": "xfs", "options": "rw"}
    if (filesystem.get("agent") != "ocf:heartbeat:Filesystem"
            or any(filesystem.get("params", {}).get(name) != value for name, value in expected.items())):
        raise RuntimeError("DB2 filesystem did not retain its agent and parameters")
    configuration = subprocess.run(["cibadmin", "--query"], capture_output=True, check=True, timeout=10)
    root = ElementTree.fromstring(configuration.stdout)
    group = root.find('./configuration/resources/group[@id="g-mcp-db2"]')
    if (group is None
            or [primitive.get("id") for primitive in group.findall("primitive")] != ["db2-virtual-ip", "db2-fs", "mcp-db2"]
            or group.find('./meta_attributes/nvpair[@name="target-role"][@value="Stopped"]') is None):
        raise RuntimeError("DB2 primitives were not created in the expected initially stopped group")
    print_pass("create_configure_db2: Created three primitives and g-mcp-db2 and verified their configuration.")


def test_cleanup_configure_db2(invoke: ToolCaller) -> None:
    stop_and_delete_resource(invoke, "g-mcp-db2", "group")
    stop_and_delete_resource(invoke, "mcp-db2", "primitive")
    stop_and_delete_resource(invoke, "db2-fs", "primitive")
    stop_and_delete_resource(invoke, "db2-virtual-ip", "primitive")
    wait_for_resource("mcp-db2", present=False)
    wait_for_resource("db2-fs", present=False)
    wait_for_resource("db2-virtual-ip", present=False)
    configuration = subprocess.run(["cibadmin", "--query"], capture_output=True, check=True, timeout=10)
    root = ElementTree.fromstring(configuration.stdout)
    if (root.find('.//group[@id="g-mcp-db2"]') is not None
            or root.find('.//primitive[@id="mcp-db2"]') is not None
            or root.find('.//primitive[@id="db2-fs"]') is not None
            or root.find('.//primitive[@id="db2-virtual-ip"]') is not None):
        raise RuntimeError("DB2 cleanup left its group or primitives configured")
    print_pass("delete_configure_group/primitive: Removed g-mcp-db2 and all three DB2 primitives.")


def test_create_configure_oracle(invoke: ToolCaller) -> None:
    call_tool(invoke, "create_configure_oracle", {"id": "mcp-oracle"})
    database = tool_response(invoke, "get_configure_primitive", {"id": "mcp-oracle"})
    expected = {"sid": "OracleDB", "home": "/srv/oracledb", "user": "oracle"}
    if (database.get("agent") != "ocf:heartbeat:oracle"
            or any(database.get("params", {}).get(name) != value for name, value in expected.items())):
        raise RuntimeError("Oracle database did not retain its agent and default parameters")
    listener = tool_response(invoke, "get_configure_primitive", {"id": "lsn-mcp-oracle"})
    if (listener.get("agent") != "ocf:heartbeat:oralsnr"
            or any(listener.get("params", {}).get(name) != value for name, value in expected.items())
            or listener.get("params", {}).get("listener") != "LISTENER"):
        raise RuntimeError("Oracle listener did not retain its agent and default parameters")
    configuration = subprocess.run(["cibadmin", "--query"], capture_output=True, check=True, timeout=10)
    root = ElementTree.fromstring(configuration.stdout)
    colocation = root.find('./configuration/constraints/rsc_colocation[@id="lsn-with-mcp-oracle"]')
    order = root.find('./configuration/constraints/rsc_order[@id="lsn-before-mcp-oracle"]')
    if (colocation is None or colocation.get("rsc") != "mcp-oracle"
            or colocation.get("with-rsc") != "lsn-mcp-oracle" or colocation.get("score") != "INFINITY"
            or order is None or order.get("first") != "lsn-mcp-oracle"
            or order.get("then") != "mcp-oracle" or order.get("kind") != "Mandatory"):
        raise RuntimeError("Oracle ordering and colocation constraints were not configured correctly")
    print_pass("create_configure_oracle: Created mcp-oracle and lsn-mcp-oracle and verified their defaults and constraints.")


def test_cleanup_configure_oracle(invoke: ToolCaller) -> None:
    stop_and_delete_resource(invoke, "mcp-oracle", "primitive")
    stop_and_delete_resource(invoke, "lsn-mcp-oracle", "primitive")
    wait_for_resource("mcp-oracle", present=False)
    wait_for_resource("lsn-mcp-oracle", present=False)
    configuration = subprocess.run(["cibadmin", "--query"], capture_output=True, check=True, timeout=10)
    root = ElementTree.fromstring(configuration.stdout)
    if (root.find('.//primitive[@id="mcp-oracle"]') is not None
            or root.find('.//primitive[@id="lsn-mcp-oracle"]') is not None
            or root.find('.//rsc_colocation[@id="lsn-with-mcp-oracle"]') is not None
            or root.find('.//rsc_order[@id="lsn-before-mcp-oracle"]') is not None):
        raise RuntimeError("Oracle cleanup left resources or constraints configured")
    print_pass("delete_configure_primitive: Removed both Oracle primitives and their constraints.")


def hawk_environment(password: str) -> dict[str, str]:
    env = {
        **os.environ,
        "HAWK_URL": os.environ.get("HAWK_URL", f"https://{gethostname()}:7630"),
        "CURL_CA_BUNDLE": os.environ.get("CURL_CA_BUNDLE", "/etc/hawk/hawk.pem"),
    }
    target = urlsplit(env["HAWK_URL"])
    port = target.port or 443
    tls_host = target.hostname
    if not tls_host:
        raise SystemExit("HAWK_URL must include a hostname.")
    if ":" in tls_host:
        tls_host = f"[{tls_host}]"
    env["HAWK_CONNECT_TO"] = f"{tls_host}:{port}:127.0.0.1:{port}"
    env["HAWK_SESSION"] = hawk_session(
        env["HAWK_URL"], env["CURL_CA_BUNDLE"], password, env.get("HAWK_CONNECT_TO")
    )
    return env


@asynccontextmanager
async def open_mcp_session(server: StdioServerParameters):
    with TemporaryFile(mode="w+t", encoding="utf-8", errors="replace") as log:
        try:
            async with stdio_client(server, errlog=log) as (reader, writer):
                async with ClientSession(reader, writer, read_timeout_seconds=timedelta(seconds=60)) as client:
                    await client.initialize()
                    yield client
        except Exception:
            log.seek(0)
            if output := log.read().strip():
                print(output, file=sys.stderr)
            raise


def run_tests(password: str, virtual_ip: str | None = None) -> None:
    resource_id = os.environ.get("MCP_TEST_RESOURCE_ID", "dummy1")
    env = hawk_environment(password)
    node = online_node()
    first = {"id": f"{resource_id}-loc1", "resource_id": resource_id, "node": node, "score": "100"}
    second = {**first, "id": f"{resource_id}-loc2", "score": "300"}
    wrapper = Path(__file__).resolve().parents[1] / "tools" / "hawk-resource-mcp.py"
    server = StdioServerParameters(command=sys.executable, args=[str(wrapper)], env=env)
    with start_blocking_portal() as portal:
        with portal.wrap_async_context_manager(open_mcp_session(server)) as client:
            invoke = partial(portal.call, client.call_tool)
            test_do_verify_health_and_configuration(invoke)
            run_resource_tests(invoke, resource_id, first, second)
            if virtual_ip:
                test_create_configure_virtual_ip(invoke, virtual_ip)
                test_cleanup_wizard_virtual_ip(invoke)
            test_create_configure_email(invoke)
            test_cleanup_configure_email(invoke)
            test_create_configure_mysql(invoke)
            test_cleanup_configure_mysql(invoke)
            test_create_configure_db2(invoke)
            test_cleanup_configure_db2(invoke)
            test_create_configure_oracle(invoke)
            test_cleanup_configure_oracle(invoke)


def run_resource_tests(invoke: ToolCaller, resource_id: str, first: dict[str, str], second: dict[str, str]) -> None:
    test_create_primitive(invoke, resource_id)
    try:
        test_check_primitive_created(resource_id)
        test_create_location(invoke, first)
        test_update_location(invoke, {**first, "score": "200"})
        test_create_location(invoke, second)
        test_delete_location(invoke, first["id"])
        test_update_primitive(invoke, resource_id)
    finally:
        test_delete_primitive(invoke, resource_id)
    test_check_primitive_deleted(resource_id)
    test_check_remaining_location_deleted(invoke, second["id"])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("-s", metavar="PASSWORD", required=True, help="Hawk password for hacluster")
    parser.add_argument("-I", "--virtual-ip", type=ipaddress.ip_interface,
                        help="Unused service IP with CIDR for the wizard creation and cleanup tests")
    arguments = parser.parse_args()
    run_tests(arguments.s, str(arguments.virtual_ip) if arguments.virtual_ip else None)


if __name__ == "__main__":
    main()
