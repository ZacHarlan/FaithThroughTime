#!/usr/bin/env bash
# Install the pinned Gitleaks release after verifying the official SHA-256.
set -euo pipefail

GITLEAKS_VERSION="${GITLEAKS_VERSION:-8.30.1}"
GITLEAKS_SHA256="${GITLEAKS_SHA256:-551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb}"
DEST_DIR="${1:-${RUNNER_TEMP:-/tmp}/gitleaks}"

mkdir -p "$DEST_DIR"
archive="$DEST_DIR/gitleaks_${GITLEAKS_VERSION}_linux_x64.tar.gz"
url="https://github.com/gitleaks/gitleaks/releases/download/v${GITLEAKS_VERSION}/gitleaks_${GITLEAKS_VERSION}_linux_x64.tar.gz"

curl -fsSL "$url" -o "$archive"
# sha256sum -c writes "filename: OK" to stdout; keep stdout reserved for the binary path.
echo "${GITLEAKS_SHA256}  ${archive}" | sha256sum -c - >&2
tar -xzf "$archive" -C "$DEST_DIR" gitleaks
rm -f "$archive"
"$DEST_DIR/gitleaks" version | grep -F "$GITLEAKS_VERSION" >&2
echo "$DEST_DIR/gitleaks"
