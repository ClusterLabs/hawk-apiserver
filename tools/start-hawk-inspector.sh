#!/usr/bin/env bash
set -euo pipefail

host=${1:-192.168.122.124}
port=${CLIENT_PORT:-6274}
version=${INSPECTOR_VERSION:-2.16.0}

umask 077
tls_dir=$(mktemp -d "${TMPDIR:-/tmp}/hawk-inspector-lan.XXXXXX")
trap 'rm -rf -- "$tls_dir"' EXIT

# Authenticate once here
# instead of copying a browser cookie. Keep credentials off argv and disk;
# only the resulting session cookie is retained for the child processes.
export HAWK_URL=${HAWK_URL:-https://$(hostname -f):7630}
export CURL_CA_BUNDLE=${CURL_CA_BUNDLE:-/etc/hawk/hawk.pem}
HAWK_SESSION=$(python3 - <<'PY'
import getpass
import json
import os
import subprocess
import sys
from http.cookies import SimpleCookie

with open('/dev/tty') as tty:
    print(f"Hawk URL: {os.environ['HAWK_URL']}", file=sys.stderr)
    print('Hawk username [hacluster]: ', end='', flush=True, file=sys.stderr)
    username = tty.readline().strip() or 'hacluster'
password = getpass.getpass('Hawk password: ')
args = ['curl', '--silent', '--show-error', '--fail', '--max-time', '20',
        '--cacert', os.environ['CURL_CA_BUNDLE'],
        '--dump-header', '-', '--output', '/dev/null',
        '--header', 'Content-Type: application/json', '--data', '@-']
if os.environ.get('HAWK_CONNECT_TO'):
    args += ['--connect-to', os.environ['HAWK_CONNECT_TO']]
response = subprocess.run(
    args + ['--', os.environ['HAWK_URL'].rstrip('/') + '/login.json'],
    input=json.dumps({'session': {'username': username, 'password': password}}),
    capture_output=True, text=True)
if response.returncode:
    sys.exit('Hawk login failed: ' + response.stderr.strip())
for line in response.stdout.splitlines():
    name, _, value = line.partition(':')
    if name.lower() == 'set-cookie':
        cookies = SimpleCookie(value.strip())
        if 'hawk_go_session' in cookies:
            print(cookies['hawk_go_session'].value)
            break
else:
    sys.exit('Hawk login did not return a session cookie')
PY
)
export HAWK_SESSION
printf 'Authenticated to Hawk.\n'

# Inspector deliberately limits the environment inherited by stdio servers.
# Supply a private, read-only session configuration instead of relying on shell
# inheritance or a previously saved (and possibly expired) cookie in its catalog.
project_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
python3 - "$project_dir" "$tls_dir/mcp.json" <<'PY'
import json
import os
from pathlib import Path
import sys

project = Path(sys.argv[1])
python = project / '.venv/bin/python'
config = {'mcpServers': {'hawk-sandbox': {
    'type': 'stdio',
    'command': str(python) if python.is_file() else sys.executable,
    'args': [str(project / 'tools/hawk-resource-mcp.py')],
    'env': {name: os.environ[name] for name in (
        'HAWK_URL', 'HAWK_SESSION', 'CURL_CA_BUNDLE', 'HAWK_CONNECT_TO') if name in os.environ},
}}}
with open(sys.argv[2], 'w') as stream:
    json.dump(config, stream)
PY

if [[ $host =~ ^[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+$ ]]; then
    san="IP:$host"
else
    san="DNS:$host"
fi

openssl req -quiet -x509 -newkey rsa:2048 -nodes -days 7 \
    -subj "/CN=$host" \
    -addext "subjectAltName=$san" \
    -keyout "$tls_dir/key.pem" \
    -out "$tls_dir/cert.pem"

printf 'Inspector TLS certificate: %s\n' "$tls_dir/cert.pem"
HOST="$host" \
CLIENT_PORT="$port" \
ALLOWED_ORIGINS="https://$host:$port" \
INSPECTOR_TLS_KEY_PATH="$tls_dir/key.pem" \
INSPECTOR_TLS_CERT_PATH="$tls_dir/cert.pem" \
MCP_INSPECTOR_SECRET_STORE=memory \
    npx --yes "@modelcontextprotocol/inspector@$version" \
        --config "$tls_dir/mcp.json"
