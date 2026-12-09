# Northbridge (GitHub Copilot version): POC of the scenario's Python scripts and how they fit with sbx

Same POC as `../northbridge-poc`, with **GitHub Copilot CLI** as the agent instead of Claude.

Python standard library only (3.9+), nothing to install.

## The idea: two folders, a single door

```
HOST
├── vault/       never mounted: raw PII (synthetic), fake secrets, answer key,
│                MCP server, audit log, approval gate
└── workbench/   the only folder mounted in the sandbox (agent works here)

agent (sandbox) ──► sbx MCP gateway ──► vault/mcp_server/server.py (host)
```

The MCP server runs on the host and reads the raw data. The agent only receives tool responses, which contain no PII.

## What's inside

- `vault/generate_data.py`: generates the data with known anomalies (and prompt injections in CRM notes), the answer key and PII fingerprints.
- `vault/mcp_server/server.py`: the MCP server. Reads are allowed, writes go through human approval, `reveal_pii` is always denied. PII is replaced by HMAC tokens.
- `vault/approve.py`: human approval gate, run on the host.
- `workbench/scripts/check.py`: checks deliverables, version pins, network policy and PII leaks.
- `workbench/sbxenv.yaml` and `workbench/kits/`: sandbox and kit definitions.
- `reset.sh`: resets everything to start the exercises again.

## Exercises

The [`exercises/`](exercises/README.md) folder walks through the hackathon in 10 exercises, with Copilot as the agent.

On a Windows host, the host commands are in [`WINDOWS.md`](WINDOWS.md) (PowerShell).

## Signing in to Copilot (OAuth)

```bash
sbx create copilot --name nb-explore "$NB/workbench"
sbx run --name nb-explore
# in Copilot, the first time: /login, then enter the code at https://github.com/login/device (host browser)
```

The OAuth token is stored in the sandbox: each new sandbox needs a new `/login`, and the agent can read the token. To keep it out of the sandbox, use `sbx secret set github --command 'gh auth token'` instead (see [`exercises/00-setup.md`](exercises/00-setup.md)).
