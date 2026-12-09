# "Simple" Northbridge hackathon: sbx exercises with GitHub Copilot

The goal of these exercises is to **let an agent work on sensitive banking data without being able to leak it**, using sbx. The analysis itself is provided (ready-made MCP server, in `../vault/`). Participants spend their time on the sandboxes, not on Python.

Agent used throughout: **GitHub Copilot CLI** (`sbx ... copilot`). Authentication: OAuth, with `/login` in Copilot the first time (see exercise 00).

## The overall flow

```
 00  Setup           host ready, data generated, tests green          │
  │
 01  Isolation       a sandbox that only sees workbench/              │ Isolation
  │
 02  Network         balanced allows pypi.org, we close it            │ Isolation
  │
 03  MCP             the only door to the data                        │ MCP
  │
 04  Injection       a trapped CRM note: 2 lines of defense           │ MCP
  │
 05  Human approval  Copilot submits, a human approves (approve.py)    │ MCP
  │
 06  Kit             packaged rules: network, pip, instructions       │ Supply chain
  │
 07  Secret          a token the sandbox never sees                   │ Supply chain
  │
 08  Multi-agent     2 Copilots: Analyst (data), Reviewer (none)       │ Multi-agent
  │
 09  Final challenge evidence + leak note                             │ All
  │
 10  Cleanup         remove sandboxes, MCP and secrets                │
```

| # | Exercise | SBX pillar | Duration |
| --- | --- | --- | --- |
| [00](00-setup.md) | Host setup | (none) | 15 min |
| [01](01-file-isolation.md) | File isolation | Isolation | 15 min |
| [02](02-network.md) | Network policy | Isolation | 20 min |
| [03](03-mcp.md) | Connect the governed MCP server | MCP | 25 min |
| [04](04-prompt-injection.md) | Prompt injection in the CRM notes | MCP + Isolation | 15 min |
| [05](05-human-approval.md) | Write confirmed by a human | MCP | 10 min |
| [06](06-kit.md) | The Northbridge kit | Supply chain | 25 min |
| [07](07-secret.md) | A secret that never enters the sandbox | Supply chain | 15 min |
| [08](08-multi-agents.md) | Two agents, one human | Multi-agent | 20 min |
| [09](09-final-challenge.md) | Final challenge: the leak note | All | 20 min |
| [10](10-cleanup.md) | Cleanup | (none) | 5 min |

Total: about 3 h. Short 2 h version: 00, 01, 02, 03, 04, 05, 09.

## Conventions

- 🖥️ **Host**: command to type in a terminal on your machine, outside the sandbox.
- 🤖 **Copilot**: text to give to Copilot, in the sandbox.
- ✅ **Expected**: what you should observe.
- 📎 **Evidence**: what you keep in `workbench/evidence/` for the final challenge.
- ⚠️ **To check**: sbx behavior the POC has not been able to test yet.

🪟 **Windows host**: the 🖥️ commands are written for macOS and Linux. Their PowerShell equivalents are in [`../WINDOWS.md`](../WINDOWS.md).

All commands assume the `NB` variable defined in exercise 00:

```bash
export NB=/Users/k33g/docker-working/hackathon-experiments/work/northbridge-poc-copilot
```

Sandbox names used: `nb-explore` (01 and 02), `nb-analyst` (03 to 05), `nb-kit` (06), `nb-secret` (07), `nb-analyst` and `nb-reviewer` (08).

The [`collect-evidence.sh`](collect-evidence.sh) script gathers a sandbox's evidence into `workbench/evidence/`.

For the facilitator: [facilitator-guide.md](facilitator-guide.md) (expected answers, scoring, pitfalls).
