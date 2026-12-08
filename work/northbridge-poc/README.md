# Northbridge: POC of the scenario's Python scripts and how they fit with sbx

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

The [`exercises/`](exercises/README.md) folder walks through the hackathon in 10 exercises, with Claude as the agent.

## Quick start with sbx

```bash
sbx mcp add northbridge --command python3 --args /absolute/path/vault/mcp_server/server.py
sbx create claude ./workbench --name nb-analyst --static-mcp northbridge
```

Don't use `--clone`: it would copy `vault/` into the sandbox too.
