#!/usr/bin/env bash
# Scan resolved NuGet lock files and other dependency manifests.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT"

OSV_BIN="${OSV_BIN:?OSV_BIN is required}"
OUT_DIR="${OUT_DIR:-$ROOT/.security-out}"

mkdir -p "$OUT_DIR"
RAW="$OUT_DIR/osv-raw.json"
REDUCED="$OUT_DIR/osv-findings.json"
SUMMARY="$OUT_DIR/osv-summary.md"
STATUS="$OUT_DIR/osv-status.txt"
PACKAGES="$OUT_DIR/osv-packages.txt"

cleanup() { rm -f "$RAW"; }
trap cleanup EXIT

if ! ls src/BibleTimeline.Web/packages.lock.json tests/BibleTimeline.Tests/packages.lock.json >/dev/null 2>&1; then
  echo "packages.lock.json is required so OSV-Scanner can inspect resolved NuGet dependencies" >&2
  echo error > "$STATUS"
  exit 2
fi

set +e
"$OSV_BIN" scan source -r \
  --all-packages \
  --config="$ROOT/osv-scanner.toml" \
  --format json \
  --output-file "$RAW" \
  --x-exclude docs \
  --x-exclude bin \
  --x-exclude obj \
  .
scan_status=$?
set -e

if [[ ! -f "$RAW" ]]; then
  echo '{"results":[]}' > "$RAW"
fi

python3 "$ROOT/scripts/security/reduce_findings.py" osv \
  --input "$RAW" \
  --output "$REDUCED" \
  --summary "$SUMMARY" \
  --packages-out "$PACKAGES"

rm -f "$RAW"

packages="$(cat "$PACKAGES")"
findings="$(python3 -c 'import json,sys; print(len(json.load(open(sys.argv[1]))))' "$REDUCED")"

if [[ "$packages" -lt 1 ]]; then
  echo "OSV-Scanner found no packages; dependency scanning did not run" >&2
  echo error > "$STATUS"
  exit 2
fi

if [[ "$scan_status" -eq 0 && "$findings" -eq 0 ]]; then
  echo clean > "$STATUS"
  exit 0
fi
if [[ "$scan_status" -eq 1 || "$findings" -gt 0 ]]; then
  echo findings > "$STATUS"
  exit 1
fi
echo error > "$STATUS"
exit "$scan_status"
