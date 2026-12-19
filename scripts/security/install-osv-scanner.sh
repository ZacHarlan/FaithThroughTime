#!/usr/bin/env bash
# Install the pinned OSV-Scanner release after verifying the official SHA-256.
set -euo pipefail

OSV_VERSION="${OSV_VERSION:-2.8.0}"
OSV_SHA256="${OSV_SHA256:-8ef2f8645e489d8801cfa658c6e7baca2a51e8972170a09e80bedd4ccb768494}"
DEST_DIR="${1:-${RUNNER_TEMP:-/tmp}/osv-scanner}"

mkdir -p "$DEST_DIR"
binary="$DEST_DIR/osv-scanner"
url="https://github.com/google/osv-scanner/releases/download/v${OSV_VERSION}/osv-scanner_linux_amd64"

curl -fsSL "$url" -o "$binary"
# sha256sum -c writes "filename: OK" to stdout; keep stdout reserved for the binary path.
echo "${OSV_SHA256}  ${binary}" | sha256sum -c - >&2
chmod +x "$binary"
"$binary" --version | grep -F "$OSV_VERSION" >&2
echo "$binary"
