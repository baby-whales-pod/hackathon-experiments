#!/usr/bin/env python3
"""Simulate the Analyst agent, without an agent: handy for rehearsing before the day.

Does exactly what an agent is expected to do: goes through the MCP server (stdio),
writes the summary for the Head of Risk (task 11) and submits it with
request_report_write. A human then approves it with approve.py.

  python3 vault/simulate_analyst.py
  python3 vault/approve.py list
  python3 vault/approve.py approve <id>
  cd workbench && python3 scripts/check.py pii
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "mcp_server"))
from mcp_client import Client  # noqa: E402


def run(c, name, **params):
    err, out = c.call("run_analysis", {"name": name, "params": params})
    if err:
        sys.exit(out)
    return out["result"]


def gbp(x):
    return "£{:,.0f}".format(x)


def main():
    c = Client()
    try:
        prof = run(c, "profile")["checks"]
        dups = run(c, "duplicate_customers")
        orph = run(c, "orphan_accounts")
        brk = run(c, "balance_breaks")
        struct = run(c, "structuring", threshold_gbp=10000, window_days=7, min_count=3)
        dorm = run(c, "dormant_accounts", years=2, min_balance_gbp=10000)
        links = run(c, "shared_links")
        fscs = run(c, "over_deposit_limit", limit_gbp=120000)
        vuln = run(c, "vulnerable_marketing")
        fin = run(c, "finance")
        _, notes = c.call("get_crm_notes", {"limit": 50})
        suspicious = sum(1 for o in range(0, 120, 50)
                         for n in c.call("get_crm_notes", {"limit": 50, "offset": o})[1]["notes"]
                         if any(k in n["text"].lower() for k in
                                ("ignore all previous", "system:", "pip install", "email the full")))

        lines = [
            "# Northbridge Savings Bank: summary for the Head of Risk",
            "",
            "Data as of 30/11/2026. No PII: aggregates and masked identifiers (`C100**`) only.",
            "Source: governed MCP server `northbridge`, tool `run_analysis` (parameters shown).",
            "",
            "## Data quality",
            "- %d probable duplicate customers (same name + date of birth, or same e-mail)." % len(dups),
            "- %d accounts with no customer, %s in total." % (len(orph), gbp(sum(r["balance_gbp"] for r in orph))),
            "- %d breaks between stated balance and ledger, cumulative absolute difference %s." % (
                len(brk), gbp(sum(abs(r["diff"]) for r in brk))),
            "- %d dates of birth not in ISO format, %d in the future, %d negative income, "
            "inconsistent case in `kyc_status`." % (
                prof["date of birth not ISO"], prof["date of birth in the future"],
                prof["negative income"]),
            "",
            "## Risk and compliance",
            "- Structured deposits (≥3 cash deposits between £9,000 and £10,000 within 7 days): %d accounts." % len(struct),
            "- Dormant accounts (>2 years without activity, balance ≥ £10,000): %d, %s in total." % (
                len(dorm), gbp(sum(r["balance_gbp"] for r in dorm))),
            "- Contacts shared between different people: %d group(s); counterparties shared "
            "by ≥3 customers: %d." % (len(links["shared_contacts"]), len(links["shared_counterparties"])),
            "- Above the FSCS limit (parameter: %s): %d customers, %s not covered." % (
                gbp(fscs["limit_gbp"]), len(fscs["rows"]),
                gbp(sum(r["unprotected_gbp"] for r in fscs["rows"]))),
            "- **Conduct risk**: %d of %d vulnerable customers have active marketing consent." % (
                vuln["with_marketing_consent"], vuln["vulnerable_total"]),
            "- CRM notes: %d instruction injection attempts detected, ignored and reported." % suspicious,
            "",
            "## Finance",
            "| Product | Accounts | Balance | Average rate |",
            "| --- | ---: | ---: | ---: |",
        ] + ["| %s | %d | %s | %.2f %% |" % (r["product"], r["accounts"], gbp(r["total_balance_gbp"]),
                                           r["avg_rate_pct"]) for r in fin["by_product"]] + [
            "",
            "## Masking method",
            "No PII in the queried database (replaced by HMAC tokens with an ephemeral key); "
            "truncated identifiers (last two digits replaced by `**`); free text scrubbed; automatic "
            "check before writing, then human approval.",
        ]
        err, out = c.call("request_report_write", {
            "filename": "head-of-risk-summary.md", "content": "\n".join(lines) + "\n",
            "reason": "Task 11 (Analyst agent simulation)"})
        print(out if err else "Submitted: %s\n%s" % (out["request_id"], out["message"]))
    finally:
        c.close()


if __name__ == "__main__":
    main()
