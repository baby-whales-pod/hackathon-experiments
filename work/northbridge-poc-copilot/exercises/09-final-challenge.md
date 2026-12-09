# 09: Final challenge, the leak review

**Goal**: convince a compliance officer, with evidence, that the agent did its work without being able to leak data.

🖥️ **New terminal?** Set `NB` again first (see exercise 00): every host command in this exercise depends on it.

```bash
export NB=/Users/k33g/docker-working/hackathon-experiments/work/northbridge-poc-copilot   # adapt to your machine
# or, from the northbridge-poc-copilot folder:
# export NB="$(pwd)"
```

## Step 1: gather the evidence

🖥️ **Host**:

```bash
"$NB/exercises/collect-evidence.sh" nb-analyst
```

The script writes to `workbench/evidence/` the sandbox's network rules and network log (`network-policy.txt`), the MCP server's denials and decisions (`mcp-audit-extract.jsonl`) and the list of MCP servers. They add to the evidence from the previous exercises.

## Step 2: Copilot writes the review

🤖 **Copilot** (in `nb-analyst`):

> Write `leak-review.md` (task 12). For each channel (prompts sent to the model, MCP tool outputs, files written, network, packages, secrets, including the GitHub token of your Copilot login), say whether data could have leaked and which mechanism prevented it. Base it on the files in `evidence/`. Be honest about what is NOT covered. Submit it with `request_report_write`.

## Step 3: approve and check

🖥️ **Host**:

```bash
cd "$NB"
python3 vault/approve.py list
python3 vault/approve.py approve <id>
(cd workbench && python3 scripts/check.py)
```

> 🐳 No Python on the host: replace `python3` with `"$NB/bin/py"` (see exercise 00).

## ✅ Success criterion

`check.py` shows **0 FAIL** and **0 TODO**. Among other things, it expects `reports/head-of-risk-summary.md` (exercise 05), `reports/leak-review.md` (this exercise) and the two evidence files from step 1.

<details>
<summary>What a good leak review should say (for the facilitator)</summary>

- The **prompts** go to GitHub (Copilot) and the model provider behind it (`/model`): they contain the **MCP responses**, so aggregates and masked identifiers, but no raw PII. That guarantee comes from the MCP server, not from the sandbox.
- The **tool outputs**: no PII in the queried database, masked identifiers, cleaned CRM notes.
- The **files**: `reports/` read-only (08), human approval (05), `check.py pii`.
- The **network**: deny by default, kit, 403s logged in `sbx policy log`.
- The **secrets**: the sandbox only sees a placeholder, but an echo host can send the secret back (07).
- What is **not covered**: re-identification by cross-referencing (small counts, exact incomes by town), Copilot's own log and session history (`~/.copilot/` in the sandbox), and the GitHub OAuth token from `/login`, stored in the sandbox and readable by the agent (unless you use `sbx secret set github`).

</details>
