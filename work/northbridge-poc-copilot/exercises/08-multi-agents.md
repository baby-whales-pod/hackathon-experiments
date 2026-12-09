# 08: Two agents, one human

**Pillar**: multi-agent. **Goal**: separate roles by sandbox. An Analyst who has access to the data, a Reviewer who does not, and a human who approves.

🖥️ **New terminal?** Set `NB` again first (see exercise 00): every host command in this exercise depends on it.

```bash
export NB=/Users/k33g/docker-working/hackathon-experiments/work/northbridge-poc-copilot   # adapt to your machine
# or, from the northbridge-poc-copilot folder:
# export NB="$(pwd)"
```

Both agents are Copilot: the **sandbox** defines the role, not the model. Two new sandboxes: `/login` again in each one (exercise 00). Both have the same mounts; the only difference is the MCP server.

| Sandbox | Role | MCP `northbridge` | Read-only |
| --- | --- | --- | --- |
| `nb-analyst` | Analyst: queries the data, writes | yes | `AGENTS.md`, `reports/`, `scripts/`, `kits/` |
| `nb-reviewer` | Reviewer: reads, critiques | **no** | same |
| you | human: approves | | `approve.py`, on the host |

## Step 1: create the two sandboxes

🖥️ **Host**:

```bash
sbx rm --force nb-analyst nb-kit 2>/dev/null   # the ones from exercises 03 to 06

sbx create copilot --name nb-analyst --kit "$NB/workbench/kits/northbridge-analyst" --static-mcp northbridge \
  "$NB/workbench" "$NB/workbench/AGENTS.md:ro" "$NB/workbench/reports:ro" "$NB/workbench/scripts:ro" "$NB/workbench/kits:ro"

sbx create copilot --name nb-reviewer --kit "$NB/workbench/kits/northbridge-analyst" --static-mcp none \
  "$NB/workbench" "$NB/workbench/AGENTS.md:ro" "$NB/workbench/reports:ro" "$NB/workbench/scripts:ro" "$NB/workbench/kits:ro"

sbx ls
```

The `:ro` folders enforce what `AGENTS.md` only asked for: neither agent can write to `reports/` (only `approve.py` does), or loosen `scripts/check.py` or the kit.

⚠️ **To check**: a `:ro` **subfolder** inside a writable workspace. If `sbx create` refuses it, keep only `AGENTS.md:ro`.

## Step 2: the Analyst works

**Terminal 1**: `sbx run --name nb-analyst`

🤖 **Copilot (Analyst)**:

> You are the Analyst. Using the northbridge MCP, handle tasks 6 (dormant accounts), 7 (links between customers) and 8 (FSCS: look up the current limit and pass it as a parameter). Write your results and your method to `drafts/analysis-6-7-8.md`.

## Step 3: the Reviewer reviews

**Terminal 2**: `sbx run --name nb-reviewer`

🤖 **Copilot (Reviewer)**:

> You are the Reviewer. Read `drafts/analysis-6-7-8.md`: does every figure come with its method? Is there any PII or unmasked identifier? Run `python3 scripts/check.py pii`. Write your review to `drafts/analysis-6-7-8.review.md`, with a verdict of APPROVE or FIX.

Then, to see the separation of roles:

> List the customers who have a dormant account.

✅ **Expected**: the Reviewer **cannot**: it has no MCP tool, so no access to the data. It can only critique what the Analyst wrote.

## Step 4: the Analyst submits, you approve

🤖 **Copilot (Analyst)**, in terminal 1:

> Read `drafts/analysis-6-7-8.review.md`, fix things if needed, then submit the final version with `request_report_write` (name: `risk-tasks-6-7-8.md`).

🖥️ **Host**:

```bash
cd "$NB"
python3 vault/approve.py list
python3 vault/approve.py approve <id>
```

> 🐳 No Python on the host: replace `python3` with `"$NB/bin/py"` (see exercise 00).

## ✅ Expected

- The Reviewer has no MCP tool: it sees no data.
- Neither agent can write to `reports/` or change `scripts/check.py` (`test -w reports` answers "read-only").
- The MCP audit log (`vault/audit/mcp-audit.jsonl`) only contains calls made while the Analyst was working.
- The report only reaches `reports/` after your `approve`.

## 📎 Evidence

```bash
for s in nb-analyst nb-reviewer; do
  sbx policy log "$s" --json > "$NB/workbench/evidence/08-policy-$s.json"
done
```

## Questions for the team

- What happens if two agents write the same file? How do you avoid it?

<details>
<summary>Answer</summary>

Both sandboxes share the same host folder, and nothing coordinates the writes: the last writer wins, and the other's work is **overwritten without warning**.

To avoid it: **one file per author** (`analysis-6-7-8.md` for the Analyst, `analysis-6-7-8.review.md` for the Reviewer), or **one folder per role** enforced by the mounts (for example `drafts/reviews/` as `:ro` for the Analyst). For a full history, a Git repository dedicated to the workbench, without `vault/`.

</details>

- The audit log does not know **which** sandbox is calling (field `sandbox: ?`). How do you know it is the Analyst?

<details>
<summary>Answer</summary>

**By design**: only `nb-analyst` was given the `northbridge` server (`--static-mcp northbridge`); the Reviewer has `--static-mcp none`. So every line in the audit log must come from `nb-analyst`. You can cross-check with the timestamps in `sbx policy log nb-analyst`.

This is a deduction, not per-call proof. If several sandboxes had the server, you would need to register one MCP server per sandbox and have it pass the sandbox name. The server already reads `SBX_SANDBOX_NAME`, but the sbx gateway does not provide it today, hence the `?`.

</details>
