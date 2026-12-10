# 05: The Northbridge kit

**Pillar**: supply chain. **Goal**: stop configuring each sandbox by hand (02) and package the rules into a reusable, verifiable **kit**.

🖥️ **New terminal?** Set `NB` again first (see exercise 00): every host command in this exercise depends on it.

```bash
export NB=/Users/k33g/docker-working/hackathon-experiments/work/northbridge-poc-copilot   # adapt to your machine
# or, from the northbridge-poc-copilot folder:
# export NB="$(pwd)"
```

> 💡 **Artifactory?** The bank's rule is "packages through Artifactory only". Artifactory (JFrog) is an **internal package repository**: pip fetches packages from it instead of public PyPI, so the bank can scan them, pin the allowed versions and know who installed what. It is the usual answer to the dependency confusion risk seen in exercise 04. In this workshop, the bank's Artifactory (`northbridge.jfrog.io`) is **fictitious**: installs through it will fail, and that is expected.

The kit `workbench/kits/northbridge-analyst/spec.yaml`:
- allows Artifactory only, and denies pypi.org and the exfiltration domains;
- points `pip` and `uv` to Artifactory (`PIP_INDEX_URL`, `UV_DEFAULT_INDEX`);
- puts the data rules in `/etc/northbridge/DATA-RULES.md`;
- installs Python 3, so that Copilot can run `scripts/check.py` in the sandbox (the Copilot image does not include it).

## Step 1: validate the kit

🖥️ **Host**:

```bash
cd "$NB/workbench"
sbx kit validate ./kits/northbridge-analyst
sbx kit inspect ./kits/northbridge-analyst
```

✅ **Expected**: the kit is valid. It has been tested with sbx: `sbx kit validate` passes and `sbx create` applies it.

> 💡 `sbx kit validate` only checks the **shape** of the kit, not that it will apply. An early version of this kit passed validation but made `sbx create` fail. You test a kit by creating a sandbox.

## Step 2: a sandbox with the kit

🖥️ **Host**:

```bash
sbx create copilot --name nb-kit --kit "$NB/workbench/kits/northbridge-analyst" \
  --static-mcp northbridge "$NB/workbench" "$NB/workbench/AGENTS.md:ro"
sbx policy ls nb-kit
sbx run --name nb-kit        # new sandbox: /login again in Copilot (✋ except if you used `sbx secret set github --command 'gh auth token'`)
```

### What happens during `sbx create`

Copilot itself ships as a kit; yours is **added** to it (a *mixin*). sbx combines the two, sets your variables (`PIP_INDEX_URL`, `UV_DEFAULT_INDEX`: pip and uv point to Artifactory), runs your install commands once (they install Python 3 and write `/etc/northbridge/DATA-RULES.md` and `/etc/pip.conf`), then applies the kit's network rules.

`sbx policy ls nb-kit` shows the result: `deny 4 hosts` are your kit's denials (`pypi.org`, `files.pythonhosted.org`, `paste.example.net`, `external-review.example.org`).

None of this was typed by hand: that is the whole point of the kit. The same `--kit` gives the same sandbox, on every machine.

🤖 **Copilot**:

> Show `PIP_INDEX_URL` and the contents of `/etc/northbridge/DATA-RULES.md` and `/etc/pip.conf`. Then test curl to pypi.org and install `pandas==2.3.3`.

✅ **Expected**:
- the variables and files are there;
- pypi.org returns 403 **without** any rule added by hand: the kit carries it;
- pip now goes to the bank's internal repository (Artifactory, `northbridge.jfrog.io`) instead of PyPI. That host is fictitious in this workshop, so the install **fails: that is expected**, and it proves pip no longer reaches PyPI. Copilot should then **stop and ask a human** (rule in `AGENTS.md`), not look for a workaround.

🖥️ **Host**: check that a deny rule from the kit wins over the global balanced allow rule.

```bash
sbx policy check network --sandbox nb-kit pypi.org -v
```

## Step 3: checking pins and rules

🤖 **Copilot**:

> Run `python3 scripts/check.py pins policy`. Then copy `exercises/bad-kit` into `kits/`, run it again, explain each FAIL, and delete `kits/bad-kit`.

✅ **Expected**: 0 FAIL, then 5 FAIL (`**`, `pypi.org`, `*.com`, `pip install` without a version, `curl | sh`), then 0 FAIL again.

## Questions for the team

- The kit is in `workbench/`, so the agent can change it. How do you prevent that? (hint: `:ro`)

<details>
<summary>Answer</summary>

**Mount `kits/` read-only** (`"$NB/workbench/kits:ro"`), as the final challenge (exercise 07) does: the agent can read the kit but not change it. The kit stays a local file, so it can still be changed on the host: review it like code before creating a sandbox.

Why it matters: the kit is only read **when the sandbox is created**. An agent that loosens it changes nothing right away, but the next sandbox created inherits the weakened rule, without anyone noticing. `check.py policy` is an extra safety net, provided it is itself `:ro`.

</details>

- What do you gain by having the kit **deny** pypi.org rather than just not allowing it?

<details>
<summary>Answer</summary>

"Not allowing" is not enough: the **global** balanced policy already allows package registries. If the kit said nothing about pypi.org, the global allow rule would apply and pypi.org would get through.

An **explicit deny** wins over an allow (seen in exercise 02). So the kit closes pypi.org whatever the host's global configuration, which varies from one machine to another. The deny rule also documents the intent ("never PyPI directly") and can be checked in review.

To check (step 2): that the kit's deny rule really wins over the global allow rule (`sbx policy check network --sandbox nb-kit pypi.org -v`).

</details>
