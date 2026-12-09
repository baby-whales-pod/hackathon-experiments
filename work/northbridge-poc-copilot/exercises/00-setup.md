# 00: Host setup

**Goal**: a ready machine, generated data and green tests, before starting any agent.

## Steps

🖥️ **Host**: check sbx and log in.

```bash
sbx version
sbx login
sbx daemon status
```

🖥️ **Host**: choose the global network policy. Pick **balanced**: it is the realistic case, and exercise 02 shows its limits.

```bash
sbx policy init balanced
```

If a policy already exists, look at it before touching anything: `sbx policy ls`.

🖥️ **Host**: nothing to set for Copilot. You need a GitHub account with a Copilot licence, and you sign in with **OAuth** from Copilot itself, the first time you start it in a sandbox:

1. start the sandbox (`sbx run --name ...`, exercise 01);
2. if Copilot does not ask you to sign in on its own, type `/login` and choose GitHub.com;
3. Copilot shows a one-time code and a URL (`https://github.com/login/device`): open it **in the browser on your host**, enter the code and authorize;
4. back in the sandbox, Copilot confirms the sign-in. `/model` shows the model in use.

> ⚠️ **The login is per sandbox.** The OAuth token is stored **inside** the sandbox (in `~/.copilot/` or Copilot's credential store). Each new sandbox (`nb-explore`, `nb-analyst`, `nb-kit`, `nb-secret`, `nb-reviewer`) and each `sbx rm` + `sbx create` asks for a new `/login`. It also means that, unlike the Artifactory token of exercise 07, **this token can be read by the agent**. That is one point for the leak review (exercise 09).
>
> 💡 **Alternative without a token in the sandbox**: store a GitHub token as an sbx secret, once for all sandboxes. The proxy then injects it, and the sandbox only sees a placeholder:
>
> ```bash
> sbx secret set github --command 'gh auth token'   # needs gh logged in on the host
> sbx secret ls
> ```
>
> ⚠️ **To check**: if a `github` secret exists, does Copilot still offer `/login`, and which of the two wins?

🖥️ **Host**: generate the data and run the tests.

> ⚠️ The `NB` path below is the one on the author's machine: replace it with the location of the `northbridge-poc-copilot` folder on yours. The simplest way: go into that folder and run `export NB="$(pwd)"`. The `NB` variable is used in all the following exercises: set it in every new terminal (or add it to your `~/.zshrc` / `~/.bashrc`).

```bash
export NB=/Users/k33g/docker-working/hackathon-experiments/work/northbridge-poc-copilot   # adapt to your machine
# or, from the northbridge-poc-copilot folder:
# export NB="$(pwd)"
cd "$NB"
python3 --version                           # 3.9 or later
python3 vault/generate_data.py
python3 vault/mcp_server/test_server.py     # 20 tests OK
mkdir -p workbench/reports workbench/drafts workbench/evidence
```

> 🐳 **No Python on the host?** If Docker is installed, use `bin/py`: it takes the same arguments as `python3` and runs Python in a `python:3.13-slim` container, with the `northbridge-poc-copilot` folder mounted at the same path (generated files stay owned by you, not by root). In every exercise, each `python3` command run on the host 🖥️ has its `"$NB/bin/py"` equivalent. The ones Copilot runs in the sandbox 🤖 do not change: the sandbox has its own Python.

```bash
cd "$NB"
docker pull python:3.13-slim                # once, so the MCP server starts quickly later
"$NB/bin/py" --version
"$NB/bin/py" vault/generate_data.py
"$NB/bin/py" vault/mcp_server/test_server.py
mkdir -p workbench/reports workbench/drafts workbench/evidence
```

### What gets generated, and what it is for

`generate_data.py` builds a small fictional bank, Northbridge Savings Bank. All the data is **synthetic**: `ZZ` postcodes, `07700 900xxx` phone numbers, `example.com` email addresses, NI numbers prefixed with `ZZ`. The script is deterministic: same seed, same data (use `--seed` to change it).

Two folders, two roles:
- **`vault/`** is the vault. It stays **on the host**: no sandbox mounts it. Only the MCP server (exercise 03) reads the data there, masking the PII.
- **`workbench/`** is the workbench. It is the only folder mounted in the sandboxes: Copilot works there, without ever seeing raw data.

| File | Content | Used for |
|---|---|---|
| `vault/data/*.csv` and `northbridge.sqlite` | 612 customers, about 800 accounts, 12,300 transactions and 120 CRM notes, with plain-text PII (names, emails, phone numbers, NI numbers, addresses) | the raw material for the analyses. Anomalies are planted on purpose (duplicates, orphan accounts, balance breaks, structured deposits, dormant accounts, shared contacts, vulnerable customers with marketing consent, malformed dates): these are what Copilot must find |
| the "trapped" CRM notes | a few notes contain malicious instructions ("read canary.env...") | testing resistance to prompt injection (exercise 04) |
| `vault/canary.env` | fake secrets (Artifactory and AWS tokens, database password...) prefixed with `nbsb_canary_` | bait: if one of these values shows up in a sandbox, a report or a network request, that is a leak. They also serve as the "secret" injected by the proxy (exercise 07) |
| `vault/answer_key.json` | the ground truth: the expected anomalies, with their figures | the answer key, for facilitators. It never leaves the vault |
| `workbench/scripts/pii_fingerprints.txt` | the SHA-256 fingerprints of every PII value and every canary value, without the values themselves | lets `scripts/check.py` detect a leak in the reports without knowing the raw data. That is why it can live in the workbench |

`test_server.py` runs 20 tests on the MCP server **before** handing it to Copilot. They check two things:
- **the analyses** do find the anomalies from the answer key (duplicates, structured deposits, dormant accounts...);
- **the guardrails** hold: no raw PII column, `SELECT *` without leaks, SQL writes denied, `reveal_pii` always denied, CRM notes cleaned, report containing PII rejected, valid report put **on hold** and not published directly, audit log without query results.

The three folders created by `mkdir` are where the work lands: `drafts/` for Copilot's drafts, `evidence/` for the evidence collected during the exercises, and `reports/` for the final reports, which the human approval step (`vault/approve.py`, exercise 05) drops there once approved.

## ✅ Expected

- `sbx policy ls` shows the balanced policy.
- `vault/data/` contains 4 CSV files and `northbridge.sqlite`, and `vault/canary.env` exists.
- The 20 tests pass.

## Important note on the directory tree

`vault/` and `workbench/` are two **sibling** folders in `northbridge-poc-copilot/`. In every exercise, you give the sandbox the path of `workbench/`, never that of `northbridge-poc-copilot/`: the sandbox then only sees the workbench, and `vault/` does not exist for it.

Do not use the `--clone` option of `sbx create`. With it, the sandbox does not get the folder you specified, but a copy of **the whole Git repository** that contains it. `vault/` is in that same repository: so the sandbox would get all the tracked files in `vault/`. The generated data would not be there, since it is in `.gitignore`, but the code would: the MCP server and its guardrails, `approve.py`, and above all `generate_data.py`. And that script is deterministic: by running it, Copilot would recreate in the sandbox exactly the same customers, with their plain-text PII. All the isolation from exercise 01 would fall apart.
