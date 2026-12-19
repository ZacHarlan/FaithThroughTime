#!/usr/bin/env bash
# Scan commits added by the pull request or push. Merge commits are included
# through git's remerge-diff. Raw reports stay off the published artifacts.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT"

GITLEAKS_BIN="${GITLEAKS_BIN:?GITLEAKS_BIN is required}"
OUT_DIR="${OUT_DIR:-$ROOT/.security-out}"
EVENT_NAME="${EVENT_NAME:-local}"
BASE_SHA="${BASE_SHA:-}"
HEAD_SHA="${HEAD_SHA:-HEAD}"
BEFORE_SHA="${BEFORE_SHA:-}"

mkdir -p "$OUT_DIR"
RAW="$OUT_DIR/gitleaks-raw.json"
REDUCED="$OUT_DIR/gitleaks-findings.json"
SUMMARY="$OUT_DIR/gitleaks-summary.md"
STATUS="$OUT_DIR/gitleaks-status.txt"
CONFIG_DIR="$(mktemp -d)"
cleanup() {
  rm -f "$RAW"
  rm -rf "$CONFIG_DIR"
}
trap cleanup EXIT

config_args=()
ignore_args=()

copy_from_base() {
  local rev="$1"
  local path="$2"
  local dest="$3"
  if [[ -n "$rev" ]] && git cat-file -e "${rev}:${path}" 2>/dev/null; then
    git show "${rev}:${path}" > "$dest"
    return 0
  fi
  return 1
}

# Prefer the base revision so a pull request cannot disable rules by editing
# the working tree. Fall back to the checked-out files when the base has none.
if copy_from_base "$BASE_SHA" ".gitleaks.toml" "$CONFIG_DIR/gitleaks.toml"; then
  config_args=(-c "$CONFIG_DIR/gitleaks.toml")
elif [[ -f .gitleaks.toml ]]; then
  config_args=(-c .gitleaks.toml)
fi

if copy_from_base "$BASE_SHA" ".gitleaksignore" "$CONFIG_DIR/gitleaksignore"; then
  ignore_args=(--gitleaks-ignore-path "$CONFIG_DIR/gitleaksignore")
elif [[ -f .gitleaksignore ]]; then
  ignore_args=(--gitleaks-ignore-path .gitleaksignore)
fi

zero_sha='^0+$'
log_opts=""
case "$EVENT_NAME" in
  pull_request)
    if [[ -z "$BASE_SHA" ]]; then
      echo "BASE_SHA is required for pull_request scans" >&2
      exit 2
    fi
    git rev-parse --verify "${BASE_SHA}^{commit}" >/dev/null
    log_opts="--remerge-diff --full-history ${BASE_SHA}..${HEAD_SHA}"
    ;;
  push)
    if [[ -z "$BEFORE_SHA" || "$BEFORE_SHA" =~ $zero_sha ]]; then
      log_opts="--remerge-diff --full-history ${HEAD_SHA}"
    else
      git rev-parse --verify "${BEFORE_SHA}^{commit}" >/dev/null
      log_opts="--remerge-diff --full-history ${BEFORE_SHA}..${HEAD_SHA}"
    fi
    ;;
  *)
    # Manual runs and local checks scan the reachable history of HEAD.
    log_opts="--remerge-diff --full-history ${HEAD_SHA}"
    ;;
esac

set +e
"$GITLEAKS_BIN" git \
  --redact \
  --no-banner \
  --no-color \
  --report-format json \
  --report-path "$RAW" \
  --log-opts="$log_opts" \
  "${config_args[@]}" \
  "${ignore_args[@]}" \
  .
scan_status=$?
set -e

if [[ ! -f "$RAW" ]]; then
  echo '[]' > "$RAW"
fi

python3 "$ROOT/scripts/security/reduce_findings.py" gitleaks \
  --input "$RAW" \
  --output "$REDUCED" \
  --summary "$SUMMARY"

# Drop the raw report before anything is uploaded or printed.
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
