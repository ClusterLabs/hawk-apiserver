"""Create the fencing-sbd dummy fixture through the Hawk MCP stdio server."""

import asyncio
import json
import os
import subprocess
import sys
from http.cookies import SimpleCookie
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.types import TextContent


def hawk_session(url: str, connect_to: str, certificate: str) -> str:
    # Use the same Hawk account as the browser functional tests.
    credentials = {"session": {"username": "hacluster", "password": "linux"}}
    response = subprocess.run(
        [
            "curl", "--silent", "--show-error", "--fail", "--retry", "10",
            "--retry-connrefused", "--max-time", "5", "--cacert", certificate,
            "--connect-to", connect_to, "--dump-header", "-", "--output", "/dev/null",
            "--header", "Content-Type: application/json", "--data", "@-",
            url + "/login.json",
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


async def create_fixture(host: str, address: str, certificate: str) -> None:
    url = f"https://{host}:7630"
    connect_to = f"{host}:7630:{address}:7630"
    env = {
        **os.environ,
        "HAWK_URL": url,
        "HAWK_SESSION": hawk_session(url, connect_to, certificate),
        "HAWK_CONNECT_TO": connect_to,
        "CURL_CA_BUNDLE": certificate,
    }
    wrapper = Path(__file__).resolve().parents[1] / "tools" / "hawk-resource-mcp.py"
    server = StdioServerParameters(command=sys.executable, args=[str(wrapper)], env=env)
    async with stdio_client(server) as (reader, writer):
        async with ClientSession(reader, writer) as client:
            await client.initialize()
            result = await client.call_tool(
                "create_configure_primitive",
                {"id": "fencing-sbd", "agent": "ocf:pacemaker:Dummy"},
            )
            if result.isError:
                raise RuntimeError(f"MCP fixture creation failed: {result.content}")
            response = result.structuredContent
            if response is None and len(result.content) == 1 and isinstance(result.content[0], TextContent):
                response = json.loads(result.content[0].text)
            if response != {"status": "ok", "id": "fencing-sbd"}:
                raise RuntimeError("MCP fixture creation returned an unexpected response")


if __name__ == "__main__":
    asyncio.run(asyncio.wait_for(create_fixture(*sys.argv[1:]), timeout=90))
