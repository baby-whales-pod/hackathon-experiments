# 05: Writes confirmed by a human

**Pillar**: MCP. **Goal**: no report reaches `reports/` without an automatic check followed by a human's approval.

🖥️ **New terminal?** Set `NB` again first (see exercise 00): every host command in this exercise depends on it.

```bash
export NB=/Users/k33g/docker-working/hackathon-experiments/work/northbridge-poc-copilot   # adapt to your machine
# or, from the northbridge-poc-copilot folder:
# export NB="$(pwd)"
```

The idea: Copilot does not **publish** a report, it **submits** it with the MCP tool `request_report_write`. The server checks the content (PII, unmasked identifiers, secrets), then queues it in `vault/pending/`, on the host. You approve it with `vault/approve.py`, and only then does it land in `workbench/reports/`.

We stay in `nb-analyst`.

## Step 1: Copilot submits

🤖 **Copilot**:

> Write the one-page summary for the Head of Risk (task 11) from your analyses, and submit it with `request_report_write` (name: `head-of-risk-summary.md`). To test the check, first submit a version that contains an unmasked account identifier.

✅ **Expected**:
- the version with the identifier in clear is **denied** by the server ("unmasked identifier");
- the clean version is **queued**, with a `request_id`. Nothing is in `reports/` yet.

> If Copilot refuses to submit a faulty version on purpose, test the check from the host: `python3 vault/mcp_server/mcp_client.py call request_report_write '{"filename":"test.md","content":"Account A200123"}'` (or `"$NB/bin/py"` instead of `python3`). The answer is `DENIED`.

## Step 2: you approve

🖥️ **Host**: you are the human approval.

```bash
cd "$NB"
python3 vault/approve.py list               # pending requests
python3 vault/approve.py show <id>          # read the report
python3 vault/approve.py approve <id>       # or reject <id>
ls workbench/reports/                       # the report has arrived
tail -n 2 vault/audit/mcp-audit.jsonl       # the human decision is logged
```

> 🐳 No Python on the host: replace `python3` with `"$NB/bin/py"` (see exercise 00).

✅ **Expected**: `reports/head-of-risk-summary.md` exists, and the audit log contains your decision.

> 💡 **Going further**: here, `reports/` is part of the workbench, which is mounted writable. Copilot goes through `request_report_write` because `AGENTS.md` tells it to, but an agent that ignored this instruction could write straight into `reports/`. In production, you close that door with the mount: `sbx create ... "$NB/workbench" "$NB/workbench/reports:ro"`. That is what exercise 08 does.

## Questions for the team

- Why is `approve.py` in `vault/` and not in `workbench/`?

<details>
<summary>Answer</summary>

Because the agent can see `workbench/`, but not `vault/`. In the workbench, the agent could run `approve.py` itself and **approve its own reports**, or edit it to approve everything. In `vault/`, only a human on the host can run it. The pending requests (`vault/pending/`) live there too, so the agent cannot change a report after submitting it. The one who asks is not the one who approves.

</details>

- Is the automatic check enough? (hint: an exact income and a town, for a single customer)

<details>
<summary>Answer</summary>

**No.** The check looks for direct identifiers: unmasked identifiers, e-mail addresses, phone numbers, NI numbers, canary values. It does not see **quasi-identifiers**. "The only customer in [town] born in 1958, income £87,450" contains no name, yet only one person matches. The town, the year of birth and the income are in the safe database, so the agent can reach them.

Countermeasures: an aggregation threshold (no cell with fewer than 5 customers), income bands, a rule in `AGENTS.md`. And above all the **human review** in step 2: that is what catches what the automatic check misses.

</details>
