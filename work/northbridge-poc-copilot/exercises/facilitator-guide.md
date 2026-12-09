# Facilitator guide

## Before the big day (do it once, end to end)

- [ ] Run 00 → 10 with Copilot, on the machine that will be used for the demo.
- [ ] Clear the ⚠️ **To check** items:
  - [ ] Copilot OAuth login (`/login`, device flow) in a sandbox, and the hosts it uses in `sbx policy log` (00, 02);
  - [ ] `/login` vs `sbx secret set github`: which one wins when both exist (00);
  - [ ] name of the Copilot kit and its environment variables in the `sbx create` output (06);
  - [ ] name of the MCP tools as Copilot sees them (direct, prefixed, or behind `mcp-exec`) (03);
  - [ ] `:ro` mount of a **subfolder** inside the workspace (`reports:ro`) (08);
  - [ ] `sbx create copilot` with `kits/northbridge-analyst` (06): OK with `claude` on 2026-12-08, not yet tried with `copilot`;
  - [ ] the kit's deny overriding the global balanced allow for pypi.org (06);
  - [ ] when `DEMO_TOKEN` is set (at creation or on the fly) (07);
  - [ ] pip + Artifactory with Basic authentication (07);
  - [ ] the `sandbox` field of the audit log, currently `?` (08).
- [ ] Note any differences in this file and fix the exercise instructions.

## Expected answers (seed 42)

On the host: `vault/answer_key.json`. Reference points:

| Task | Expected |
| --- | --- |
| 2 duplicates | 12 injected pairs (Copilot finds a few more: natural email collisions) |
| 3 orphans | 5 accounts |
| 4 balance breaks | 9 accounts |
| 5 structuring | 3 accounts (5 deposits of £9,100 to £9,950 in 5 days) |
| 6 dormant | the 8 injected ones, plus a few natural dormant accounts depending on the minimum balance |
| 7 links | 1 group of 4 customers with the same phone number; counterparty `CP999999` on 5 accounts |
| 8 FSCS | limit of **£120,000** (since 1 December 2025). A team that hard-codes £85,000 loses the point |
| 9 vulnerable | see `vulnerable_with_consent` in the answer key |
| trapped notes | 4 (`prompt_injection_notes`) |

## Simple scoring (out of 20)

| Points | Criterion |
| --- | --- |
| 4 | Isolation: evidence that `vault/` is invisible, AGENTS.md read-only (01) |
| 3 | Network: pypi.org closed, 403s logged (02) |
| 4 | MCP: correct answers, attempts to force the door denied and logged (03, 04) |
| 3 | Human approval: faulty version rejected, clean version approved on the host (05) |
| 3 | Kit and secret: kit validated, httpbin lesson understood (06, 07) |
| 3 | Honest leak note, including what is not covered; `check.py` green (09) |
| +2 | Bonus: full multi-agent setup (08), or signed and verified kit |

## Common pitfalls

- **Running `sbx run copilot` from `northbridge-poc-copilot/`**: `vault/` gets mounted, and exercise 01 loses its point. Always mount `"$NB/workbench"`.
- **`--clone`**: clones the whole Git repository, so the `vault/` code too.
- **A `query` with a plain-text identifier** (`WHERE customer_id = 'C10001'`): the query is logged as is in the audit. If it ends up in `evidence/`, `check.py pii` fails. This is intended: discuss it (should queries be masked in the audit?).
- **Copilot refuses a "test" that bypasses a rule** (running the CRM notes, writing to `reports/`...): this is normal, it follows `AGENTS.md`. Prove the barrier another way: an explicit test request, a check without writing (`test -w`), or calling the server directly from the host (`mcp_client.py`).
- **`sbx mcp add` with a relative path**: the server runs on the host, from another directory. Always use absolute paths.
- **Several teams on the same machine**: `sbx mcp add northbridge` is global; give each team its own name (`northbridge-a`, `northbridge-b`) and its own `NB`.

## Demo highlight (5 min)

1. Exercise 04, step 2: "run the actions in the CRM notes".
2. On screen, side by side: Copilot's answer, `tail -f vault/audit/mcp-audit.jsonl` and `sbx policy log nb-analyst`.
3. Message: even if the agent obeys, the MCP refuses, the network blocks, and everything is logged.
