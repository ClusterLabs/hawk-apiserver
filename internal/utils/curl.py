"""Run curl for the Python MCP wrapper."""

import subprocess


def request(
    url: str,
    headers: dict[str, str],
    *,
    data: str | None = None,
    connect_to: str | None = None,
) -> tuple[str, str]:
    """Return the response body and HTTP status separately."""
    args = ["curl", "--silent", "--show-error", "--max-time", "60"]
    if connect_to:
        args += ["--connect-to", connect_to]
    if data is not None:
        args += ["--data", data]
    result = subprocess.run(
        args + ["--header", "@-", "--write-out", "\n%{http_code}", "--", url],
        input="".join(f"{name}: {value}\n" for name, value in headers.items()),
        capture_output=True,
        text=True,
    )
    if result.returncode:
        raise RuntimeError(result.stderr.strip())
    body, _, status = result.stdout.rpartition("\n")
    return body, status
