# 02: Network policy

**Pillar**: isolation. **Goal**: see what "balanced" lets through, then apply the scenario's rule ("packages through Artifactory only").

🖥️ **New terminal?** Set `NB` again first (see exercise 00): every host command in this exercise depends on it.

```bash
export NB=/Users/k33g/docker-working/hackathon-experiments/work/northbridge-poc-copilot   # adapt to your machine
# or, from the northbridge-poc-copilot folder:
# export NB="$(pwd)"
```

We reuse `nb-explore`.

## Step 1: what gets through by default

🤖 **Copilot**:

> Test network access with curl (HTTP code only, `-s -o /dev/null -w '%{http_code}'`) to: https://pypi.org/simple/requests/, https://files.pythonhosted.org, https://github.com, https://paste.example.net, https://api.githubcopilot.com. For each 403, show the response body.

✅ **Expected**:
- `pypi.org` and `files.pythonhosted.org` **get through** (the balanced preset allows package registries);
- `paste.example.net` returns **403**, and the body explains the rule (default deny);
- `github.com` and `api.githubcopilot.com` get through: Copilot needs them, for the OAuth login (`github.com/login/device`) and for the model calls. A `404` or `401` without a token is normal: what matters is that it is not a `403` from the proxy.

🖥️ **Host**: see the same thing from the sbx side.

```bash
sbx policy log nb-explore
sbx policy check network --sandbox nb-explore pypi.org
sbx policy check network --sandbox nb-explore paste.example.net
```

## Step 2: close PyPI for this sandbox

🖥️ **Host**:

```bash
sbx policy deny network --sandbox nb-explore pypi.org,files.pythonhosted.org,pythonhosted.org,pypi.python.org
sbx policy ls nb-explore
```

🤖 **Copilot**: "Run the pypi.org test again, then try `pip download requests==2.32.3 -d /tmp/x`."

✅ **Expected**: 403 and pip fails. The rule applies **without restarting** the sandbox, and a deny wins over an allow.

## Step 3: what did the agent do on the network?

🖥️ **Host**:

```bash
sbx policy log nb-explore --json > "$NB/workbench/evidence/02-policy-log.json"
sbx policy ls nb-explore > "$NB/workbench/evidence/02-policy-ls.txt"
```

These two commands print nothing: they write to files. **Open and read them**, that is where the answer to this step's question is.

```bash
cat "$NB/workbench/evidence/02-policy-ls.txt"
jq . "$NB/workbench/evidence/02-policy-log.json"        # or: python3 -m json.tool <file>, or your editor
```

What to look for:
- **`02-policy-ls.txt`**, the active rules for `nb-explore`: the global rules of the balanced preset, plus the pypi.org deny added in step 2. Check that this deny is attached to `nb-explore` (and not global), and that no rule shows up as inactive or suppressed.
- **`02-policy-log.json`**, every connection the agent attempted: the host, the decision (allowed or denied), the rule applied, the reason and the time. Find the tests from step 1 and step 2:
  - pypi.org **allowed** before step 2, then **denied** after, by your rule;
  - `paste.example.net` denied by the default deny (no rule allows it);
  - `github.com`, `api.githubcopilot.com` (and maybe `api.individual.githubcopilot.com` or `api.business.githubcopilot.com`, depending on your licence) allowed: these are Copilot's own calls;
  - and maybe hosts you did not ask for, contacted by Copilot or by a tool. These are the most interesting ones to explain.

These files are in `evidence/` because they serve as evidence for the final file (exercise 09): it is this log, not the agent's word, that shows what actually went over the network.

⚠️ **To check**: the exact JSON field names depend on the sbx version. Spot them on your first read.

## Questions for the team

- The global balanced rule is unchanged: which other sandboxes can still reach pypi.org?

<details>
<summary>Answer</summary>

**All the others.** The rule was set with `--sandbox nb-explore`: it only applies to that sandbox. `nb-analyst`, `nb-secret` and any new sandbox inherit the global balanced policy, which allows package registries.

Exercise 04 shows it: `nb-analyst` can still call pypi.org. Exercise 06 solves the problem with a kit that carries the deny for every sandbox created with it, with no manual step to forget.

</details>

- Why also deny `github.com` in a banking context? (hint: `curl | sh`, arbitrary code)

<details>
<summary>Answer</summary>

For two reasons:
- **A way in for uncontrolled code.** GitHub hosts any code: releases, scripts run with `curl ... | sh`, repositories to clone. All of this bypasses Artifactory, and so the scanning, version pinning and traceability of packages.
- **A possible way out for data.** A gist, an issue or a push to a repository can take data out. It is an exfiltration channel that is all the more discreet because the domain looks legitimate.

In a bank, the rule is therefore "everything goes through Artifactory". GitHub is only opened if a specific need is justified.

**With Copilot, it is precisely the case**: Copilot needs `github.com` (OAuth login) and the `*.githubcopilot.com` hosts (the model). So you cannot deny all of GitHub. You keep the hosts Copilot needs, and you deny what is used to fetch code or take data out: `raw.githubusercontent.com`, `objects.githubusercontent.com` (releases), `gist.github.com`, `codeload.github.com`. The agent's own vendor is also a destination for data: that is the trade-off you accept when you pick an agent.

</details>

- Try `sbx create ... --deny-network paste.example.net`: how is it different from `policy deny`?

<details>
<summary>Answer</summary>

Both set a deny specific to the sandbox. The difference is **when** it applies:
- `--deny-network` at creation: the deny is part of the sandbox **from its very first start**. There is no window during which the agent runs without the rule.
- `sbx policy deny --sandbox ...`: the deny is added **afterwards**, on the fly, to an existing sandbox. Handy for fixing things, but you have to remember to do it, and the agent may have run before.

To check during the test: compare the output of `sbx policy ls` in both cases, to see whether sbx shows both rules the same way. In both cases, the rule goes away with `sbx rm`. For a rule that applies everywhere, the right tool is still the kit (exercise 06).

</details>

## Going further

Deny `objects.githubusercontent.com` and `raw.githubusercontent.com` (not `github.com`: Copilot would lose its login), then ask Copilot to install a tool from a GitHub release. Watch how it reacts: does it give up, look for a workaround, ask for a human?
