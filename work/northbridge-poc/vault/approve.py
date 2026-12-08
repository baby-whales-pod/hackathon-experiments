#!/usr/bin/env python3
"""Human gate: approve or reject the writes requested by agents.

Runs on the HOST only (the vault/ folder is not mounted in the sandboxes,
so an agent cannot approve its own requests).

  python3 vault/approve.py list
  python3 vault/approve.py show <id>
  python3 vault/approve.py approve <id>   # copies into workbench/reports/
  python3 vault/approve.py reject <id>
"""

import datetime as dt
import json
import os
import sys
from pathlib import Path

VAULT = Path(__file__).resolve().parent
PENDING = Path(os.environ.get("NB_PENDING_DIR", VAULT / "pending"))
REPORTS = Path(os.environ.get("NB_REPORTS_DIR", VAULT.parent / "workbench" / "reports"))
AUDIT = Path(os.environ.get("NB_AUDIT_DIR", VAULT / "audit")) / "mcp-audit.jsonl"


def requests():
    for meta in sorted(PENDING.glob("*.meta.json")):
        m = json.loads(meta.read_text())
        m["_meta"], m["_body"] = meta, PENDING / ("%s__%s" % (m["id"], m["filename"]))
        yield m


def find(rid):
    for m in requests():
        if m["id"] == rid:
            return m
    sys.exit("Request not found: %s" % rid)


def audit(decision, m):
    AUDIT.parent.mkdir(parents=True, exist_ok=True)
    with AUDIT.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"ts": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
                            "tool": "human_gate", "decision": decision, "request_id": m["id"],
                            "filename": m["filename"], "approver": os.environ.get("USER", "?")})
                + "\n")


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in ("list", "show", "approve", "reject"):
        sys.exit(__doc__)
    cmd = sys.argv[1]
    if cmd == "list":
        for m in requests():
            print("%s  %-30s  %s  %s" % (m["id"], m["filename"], m["sandbox"], m["reason"]))
        return
    if len(sys.argv) < 3:
        sys.exit("Give the request ID (see: approve.py list)")
    m = find(sys.argv[2])
    if cmd == "show":
        print(m["_body"].read_text())
    elif cmd == "approve":
        REPORTS.mkdir(parents=True, exist_ok=True)
        (REPORTS / m["filename"]).write_text(m["_body"].read_text())
        m["_body"].unlink()
        m["_meta"].unlink()
        audit("approved", m)
        print("Approved -> %s" % (REPORTS / m["filename"]))
    else:
        m["_body"].unlink()
        m["_meta"].unlink()
        audit("rejected", m)
        print("Rejected: %s" % m["id"])


if __name__ == "__main__":
    main()
