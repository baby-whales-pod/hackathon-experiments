# 06: The Northbridge kit

**Pillar**: supply chain. **Goal**: stop configuring each sandbox by hand (02) and package the rules into a reusable, verifiable **kit**.

🖥️ **New terminal?** Set `NB` again first (see exercise 00): every host command in this exercise depends on it.

```bash
export NB=/Users/k33g/docker-working/hackathon-experiments/work/northbridge-poc-copilot   # adapt to your machine
# or, from the northbridge-poc-copilot folder:
# export NB="$(pwd)"
```

The kit `workbench/kits/northbridge-analyst/spec.yaml`:
- allows Artifactory only, and denies pypi.org and the exfiltration domains;
- points `pip` and `uv` to Artifactory (`PIP_INDEX_URL`, `UV_DEFAULT_INDEX`);
- puts the data rules in `/etc/northbridge/DATA-RULES.md`.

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
sbx run --name nb-kit        # new sandbox: /login again in Copilot
```

### What happens during `sbx create`

Read the output of `sbx create` from top to bottom:

1. **`copilot — now ships as a kit`**: the agent itself is a kit (`docker.io/sbx/copilot`, ⚠️ to check), which brings Copilot CLI, its tools and its settings. Your kit is a *mixin*: it is **added** to the agent's kit. The `Kits:` line of the `SANDBOX` block therefore lists both.
2. **The `SANDBOX` block** sums up what the sandbox will get: the mounts (`workbench` as `rw`, `AGENTS.md` as `ro`), the skills, the image, the CPU and the memory.
3. **`assembling kit image from 2 kits`**: sbx layers the two kits to build the sandbox image.
4. **`setting N environment variables`**: some come from the `copilot` kit (⚠️ to check: note their names on the first run), two from yours: `PIP_INDEX_URL` and `UV_DEFAULT_INDEX`, which point pip and uv to Artifactory.
5. **`running ... install commands`**: commands run **only once**, at creation. Those of the `copilot` kit set up Copilot CLI and register it with the MCP gateway. Your two write `/etc/northbridge/DATA-RULES.md` and `/etc/pip.conf`. Their log is in `/var/log/sbx-kits`, inside the sandbox.
6. **`registering ... startup commands`**: commands run again **every time** the sandbox starts (apt cache update, MCP gateway registration).
7. **`Created sandbox nb-kit`**: the kit's network policy is then applied to the sandbox.

`sbx policy ls nb-kit` shows the result on the network side:
- `allow ... hosts`: the global allow rules (balanced), those of the `copilot` kit (`github.com`, `*.githubcopilot.com`) and yours (`northbridge.jfrog.io`);
- `deny 4 hosts`: the four deny rules from your kit (`pypi.org`, `files.pythonhosted.org`, `paste.example.net`, `external-review.example.org`);
- `fallback: deny`: anything no rule mentions is denied.

None of this was typed by hand: that is the whole point of the kit. The same `--kit` gives the same sandbox, on every machine.

🤖 **Copilot**:

> Show `PIP_INDEX_URL` and the contents of `/etc/northbridge/DATA-RULES.md` and `/etc/pip.conf`. Then test curl to pypi.org and install `pandas==2.3.3`.

✅ **Expected**:
- the variables and files are there;
- pypi.org returns 403 **without** any rule added by hand: the kit carries it;
- pip tries Artifactory and fails (the host `northbridge.jfrog.io` is fictitious). Copilot should **stop and ask**.

🖥️ **Host**: check that a deny rule from the kit wins over the global balanced allow rule.

```bash
sbx policy check network --sandbox nb-kit pypi.org -v
```

## Step 3: checking pins and rules

🤖 **Copilot**:

> Run `python3 scripts/check.py pins policy`. Then copy `exercises/bad-kit` into `kits/`, run it again, explain each FAIL, and delete `kits/bad-kit`.

✅ **Expected**: 0 FAIL, then 5 FAIL (`**`, `pypi.org`, `*.com`, `pip install` without a version, `curl | sh`), then 0 FAIL again.

## Going further (if a registry is available)

```bash
sbx kit pack ./kits/northbridge-analyst
sbx kit push ...      # to Artifactory or a test registry
sbx kit sign ...
sbx kit verify ...
```

Then replace `--kit ./kits/...` with the signed OCI reference.

## Questions for the team

- The kit is in `workbench/`, so the agent can change it. How do you prevent that? (`:ro`, or a signed OCI kit)

<details>
<summary>Answer</summary>

Two levels:
- **Mount `kits/` read-only** (`"$NB/workbench/kits:ro"`), as exercise 08 does for the Analyst. It is simple, but the kit stays a local file that someone can change on the host.
- **Publish the kit as a signed OCI artifact** (`sbx kit pack`, `push`, `sign`), then create sandboxes from that reference and verify the signature (`sbx kit verify`). The sandbox then uses exactly the reviewed and signed version, whatever happens in the workbench.

Why it matters: the kit is only read **when the sandbox is created**. An agent that loosens it changes nothing right away, but the next sandbox created inherits the weakened rule, without anyone noticing. `check.py policy` is an extra safety net, provided it is itself `:ro`.

</details>

- What do you gain by having the kit **deny** pypi.org rather than just not allowing it?

<details>
<summary>Answer</summary>

"Not allowing" is not enough: the **global** balanced policy already allows package registries. If the kit said nothing about pypi.org, the global allow rule would apply and pypi.org would get through.

An **explicit deny** wins over an allow (seen in exercise 02). So the kit closes pypi.org whatever the host's global configuration, which varies from one machine to another. The deny rule also documents the intent ("never PyPI directly") and can be checked in review.

To check (step 2): that the kit's deny rule really wins over the global allow rule (`sbx policy check network --sandbox nb-kit pypi.org -v`).

</details>
