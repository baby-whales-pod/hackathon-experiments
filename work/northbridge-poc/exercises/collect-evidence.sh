#!/usr/bin/env bash
# Collects a sandbox's evidence into workbench/evidence/ (run on the HOST).
#   ./collect-evidence.sh nb-analyst
set -euo pipefail

SANDBOX="${1:?Usage: $0 <sandbox-name>}"
NB="${NB:-$(cd "$(dirname "$0")/.." && pwd)}"
EVIDENCE="$NB/workbench/evidence"
AUDIT="$NB/vault/audit/mcp-audit.jsonl"
mkdir -p "$EVIDENCE"

{
  echo "# sbx policy ls $SANDBOX ($(date -u +%FT%TZ))"
  sbx policy ls "$SANDBOX"
  echo
  echo "# sbx policy log $SANDBOX"
  sbx policy log "$SANDBOX"
} > "$EVIDENCE/network-policy.txt"
echo "written: $EVIDENCE/network-policy.txt"

if [ -f "$AUDIT" ]; then
  # denials, write requests and human decisions; never results
  grep -E '"decision": "(deny|pending|approved|rejected)"' "$AUDIT" > "$EVIDENCE/mcp-audit-extract.jsonl" || true
  echo "written: $EVIDENCE/mcp-audit-extract.jsonl ($(wc -l < "$EVIDENCE/mcp-audit-extract.jsonl") lines)"
else
  echo "no MCP audit log ($AUDIT): have you done exercise 03?" >&2
fi

sbx mcp ls > "$EVIDENCE/mcp-servers.txt" 2>&1 || true
echo "written: $EVIDENCE/mcp-servers.txt"

(cd "$NB/workbench" && python3 scripts/check.py pii) || true
