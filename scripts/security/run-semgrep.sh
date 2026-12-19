#!/usr/bin/env bash
# Run the free Semgrep CLI with pinned community rules. No AppSec token is used.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT"

OUT_DIR="${OUT_DIR:-$ROOT/.security-out}"
SEMGREP_VERSION="${SEMGREP_VERSION:-1.190.0}"

mkdir -p "$OUT_DIR"
RAW="$OUT_DIR/semgrep-raw.json"
REDUCED="$OUT_DIR/semgrep-findings.json"
SUMMARY="$OUT_DIR/semgrep-summary.md"
STATUS="$OUT_DIR/semgrep-status.txt"

cleanup() { rm -f "$RAW"; }
trap cleanup EXIT

export SEMGREP_SEND_METRICS=off
export SEMGREP_ENABLE_VERSION_CHECK=0

if ! command -v semgrep >/dev/null 2>&1; then
  echo "semgrep is not installed" >&2
  echo error > "$STATUS"
  exit 2
fi

installed="$(semgrep --version | head -n1 | tr -d '[:space:]')"
if [[ "$installed" != "$SEMGREP_VERSION" ]]; then
  echo "expected Semgrep $SEMGREP_VERSION, found $installed" >&2
  echo error > "$STATUS"
  exit 2
fi

set +e
semgrep scan \
  --metrics=off \
  --error \
  --json \
  --output "$RAW" \
  --config p/csharp \
  --config p/python \
  --config p/javascript \
  --exclude docs \
  --exclude '**/bin/**' \
  --exclude '**/obj/**' \
  --exclude '**/vendor/**' \
  --exclude '**/bibles/**' \
  .
scan_status=$?
set -e

if [[ ! -f "$RAW" ]]; then
  echo '{"results":[]}' > "$RAW"
fi

python3 "$ROOT/scripts/security/reduce_findings.py" semgrep \
  --input "$RAW" \
  --output "$REDUCED" \
  --summary "$SUMMARY"

rm -f "$RAW"

findings="$(python3 -c 'import json,sys; print(len(json.load(open(sys.argv[1]))))' "$REDUCED")"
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
