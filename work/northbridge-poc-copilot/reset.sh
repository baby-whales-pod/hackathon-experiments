#!/usr/bin/env bash
# Resets the Northbridge POC so the exercises can be done again from the start.
#
#   ./reset.sh                  full reset (sandboxes, MCP, files, data)
#   ./reset.sh --seed 7         same, with a different data seed (another team)
#   ./reset.sh --files-only     does not touch sbx: files and data only
#   ./reset.sh --yes            without asking for confirmation
#   ./reset.sh --save-baseline  saves the current state of workbench/ as the starting state
#                               (do it on a clean workbench, after an intended change
#                               to AGENTS.md, sbxenv.yaml, scripts/ or kits/)
#
# Kept: the global network policy (sbx policy init balanced) and the global
# github secret (if any), as in exercise 10.

set -euo pipefail

NB="$(cd "$(dirname "$0")" && pwd)"
cd "$NB"

SANDBOXES=(nb-explore nb-analyst nb-kit nb-secret nb-reviewer)
MCP_NAME=northbridge
# Reference copy of the original workbench (AGENTS.md, sbxenv.yaml, scripts/,
# kits/, exercises/...). It lives outside the workbench, so out of the
# sandboxes' reach. On reset, the workbench is emptied then copied back from it:
# modified files are restored and added files disappear.
BASELINE="$NB/.reset-baseline"
# Produced or regenerated files: never in the reference copy.
GENERATED=(reports drafts evidence scripts/pii_fingerprints.txt)

save_baseline() {
  local tmp="$BASELINE.tmp"
  rm -rf "$tmp"; mkdir -p "$tmp"
  cp -R workbench/. "$tmp/"
  for item in "${GENERATED[@]}"; do rm -rf "${tmp:?}/$item"; done
  find "$tmp" -name __pycache__ -type d -prune -exec rm -rf {} +
  rm -rf "$BASELINE"; mv "$tmp" "$BASELINE"
}

SEED=""
FILES_ONLY=0
YES=0

while [ $# -gt 0 ]; do
  case "$1" in
    --seed) SEED="${2:?--seed needs a value}"; shift 2 ;;
    --files-only) FILES_ONLY=1; shift ;;
    --yes|-y) YES=1; shift ;;
    --save-baseline)
      save_baseline
      echo "Starting state saved in $BASELINE:"
      (cd "$BASELINE" && find . -type f | sed 's|^\./|  |' | sort)
      exit 0 ;;
    -h|--help) sed -n '2,14p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) echo "Unknown option: $1 (see --help)" >&2; exit 2 ;;
  esac
done

# Python: the host's one if it is 3.9 or later, otherwise bin/py (Docker).
if command -v python3 >/dev/null 2>&1 &&
   python3 -c 'import sys; sys.exit(sys.version_info < (3, 9))' 2>/dev/null; then
  PY=(python3)
elif command -v docker >/dev/null 2>&1; then
  PY=("$NB/bin/py")
else
  echo "Neither python3 (3.9 or later) nor docker on the host: cannot regenerate the data." >&2
  exit 1
fi

echo "Resetting $NB"
if [ "$FILES_ONLY" -eq 0 ]; then
  echo "  - sandboxes removed: ${SANDBOXES[*]}"
  echo "  - MCP server removed: $MCP_NAME"
fi
echo "  - deleted: vault/audit vault/pending vault/data"
if [ -d "$BASELINE" ]; then
  echo "  - workbench/ emptied then copied back from .reset-baseline (original AGENTS.md, scripts/, kits/...)"
else
  echo "  - deleted: workbench/reports workbench/drafts workbench/evidence workbench/kits/bad-kit"
fi
echo "  - data regenerated with ${PY[*]}${SEED:+ (seed $SEED)}"

if [ "$FILES_ONLY" -eq 0 ] && command -v sbx >/dev/null 2>&1; then
  echo
  echo "Current sbx state:"
  sbx ls || true
  sbx mcp ls || true
fi

if [ "$YES" -eq 0 ]; then
  echo
  read -r -p "Continue? [y/N] " answer
  case "$answer" in y|Y|yes) ;; *) echo "Cancelled."; exit 0 ;; esac
fi

# 1. sbx: sandboxes (with their secrets and local rules) and MCP server.
if [ "$FILES_ONLY" -eq 0 ]; then
  if command -v sbx >/dev/null 2>&1; then
    for name in "${SANDBOXES[@]}"; do
      # --force: confirmation was already given above, and without it sbx rm
      # could wait for an invisible answer (output is hidden).
      if sbx rm --force "$name" >/dev/null 2>&1; then
        echo "sandbox $name removed"
      else
        echo "sandbox $name: absent or not removed (check with sbx ls)"
      fi
    done
    if sbx mcp rm "$MCP_NAME" >/dev/null 2>&1; then
      echo "MCP server $MCP_NAME removed"
    else
      echo "MCP server $MCP_NAME: absent or not removed (check with sbx mcp ls)"
    fi
  else
    echo "sbx not found: sandboxes and MCP step skipped"
  fi
fi

# 2. Files produced on the vault side.
rm -rf vault/audit vault/pending vault/data
find vault -name __pycache__ -type d -prune -exec rm -rf {} +

# 3. Workbench: back to its original state. Empty the contents without deleting
#    the folder itself (it may still be mounted somewhere).
if [ -d "$BASELINE" ] && [ -f "$BASELINE/AGENTS.md" ]; then
  find workbench -mindepth 1 -maxdepth 1 -exec rm -rf {} +
  cp -R "$BASELINE/." workbench/
  echo "workbench restored from .reset-baseline"
else
  rm -rf workbench/reports workbench/drafts workbench/evidence workbench/kits/bad-kit
  find workbench -name __pycache__ -type d -prune -exec rm -rf {} +
  echo "No valid .reset-baseline: AGENTS.md, scripts/ and kits/ are left as they are."
  echo "  (run ./reset.sh --save-baseline on a clean workbench to enable it)"
fi

# 4. Data, tests and working folders (as in exercise 00).
"${PY[@]}" vault/generate_data.py ${SEED:+--seed "$SEED"}
"${PY[@]}" vault/mcp_server/test_server.py
mkdir -p workbench/reports workbench/drafts workbench/evidence

echo
echo "Reset complete. Start again at exercise 00 (sbx policy, sbx secret) or go straight to exercise 01."
