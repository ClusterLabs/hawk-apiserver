#!/usr/bin/env bash
set -euo pipefail

host=${1:-192.168.122.124}
port=${CLIENT_PORT:-6274}
version=${INSPECTOR_VERSION:-2.16.0}

umask 077
tls_dir=$(mktemp -d "${TMPDIR:-/tmp}/hawk-inspector-lan.XXXXXX")
trap 'rm -rf -- "$tls_dir"' EXIT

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
    npx --yes "@modelcontextprotocol/inspector@$version"
