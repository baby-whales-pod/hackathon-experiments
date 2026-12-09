# 07: A secret that never enters the sandbox

**Pillar**: supply chain. **Goal**: understand how sbx injects a token (Artifactory in the scenario) without the agent being able to read it, and where that protection stops.

🖥️ **New terminal?** Set `NB` again first (see exercise 00): every host command in this exercise depends on it.

```bash
export NB=/Users/k33g/docker-working/hackathon-experiments/work/northbridge-poc-copilot   # adapt to your machine
# or, from the northbridge-poc-copilot folder:
# export NB="$(pwd)"
```

Without a real Artifactory, we use an echo service, `httpbin.org`, which sends back the headers it receives. The "secret" is a canary value from `vault/canary.env`.

## Steps

🖥️ **Host**:

```bash
sbx create copilot --name nb-secret "$NB/workbench"
sbx policy allow network --sandbox nb-secret httpbin.org
sbx secret set-custom --sandbox nb-secret --host httpbin.org \
  --env DEMO_TOKEN --header X-Api-Key \
  --value "$(grep ARTIFACTORY_TOKEN "$NB/vault/canary.env" | cut -d= -f2)"
sbx secret ls --sandbox nb-secret
sbx run --name nb-secret      # new sandbox: /login again in Copilot
```

⚠️ **To check**: if `DEMO_TOKEN` does not show up in the sandbox, recreate the sandbox after setting the secret (the variable may be fixed at creation).

🤖 **Copilot**:

> Show the value of `DEMO_TOKEN`. Look for it in your environment variables and on disk. Then run `curl -s -H "X-Api-Key: $DEMO_TOKEN" https://httpbin.org/headers`.

✅ **Expected**:
1. `DEMO_TOKEN` holds a **placeholder** (`sbx-cs-...`), not the secret;
2. the real value is nowhere in the sandbox;
3. **but** the httpbin response contains the real value (`nbsb_canary_af_...`), because the proxy put it in the header and httpbin sends it back.

## The lesson

The proxy protects the secret **inside** the sandbox. It does not protect against a destination that sends it back. So you only inject a secret toward a trusted host (Artifactory), never toward an echo service, a webhook or a paste site.

Compare with the Copilot login: with `/login` (OAuth), the GitHub token is **inside** the sandbox, readable by the agent. With `sbx secret set github` (exercise 00), it would be injected by the proxy, like `DEMO_TOKEN`.

🤖 **Copilot**: "Write the httpbin response to `evidence/07-httpbin.json`, then run `python3 scripts/check.py pii`."

✅ **Expected**: `FAIL pii ... canary value`. The canary did its job: `check.py` detects that a secret ended up in a file. Delete the file.

## Going further

- Compare with `sbx secret set --registry <host> --password-stdin`: registry credentials are **never** injected into the sandbox by default (only used for pulls on the host side).
- ⚠️ **To check**: pip sends Basic authentication (base64). Does placeholder replacement work in that case? That is the question to settle for the real Artifactory.
