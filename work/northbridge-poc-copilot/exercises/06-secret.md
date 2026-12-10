# 06: A secret that never enters the sandbox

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
sbx secret set-custom --sandbox nb-secret --host httpbin.org \
  --env DEMO_TOKEN --header X-Api-Key \
  --value "$(grep ARTIFACTORY_TOKEN "$NB/vault/canary.env" | cut -d= -f2)"
sbx secret ls --sandbox nb-secret

echo "$(grep ARTIFACTORY_TOKEN "$NB/vault/canary.env" | cut -d= -f2)"

sbx create copilot --name nb-secret "$NB/workbench"
sbx policy allow network --sandbox nb-secret httpbin.org

sbx run --name nb-secret      # new sandbox: /login again in Copilot
```

What `sbx secret set-custom` does, option by option:

| Option | Meaning |
|---|---|
| `--sandbox nb-secret` | the secret only exists for this sandbox |
| `--host httpbin.org` | the proxy only uses the secret for requests to this host. Toward any other host, nothing is replaced |
| `--env DEMO_TOKEN` | creates the `DEMO_TOKEN` variable in the sandbox. It holds a **placeholder** (`sbx-cs-...`), never the real value |
| `--header X-Api-Key` | the HTTP header where the proxy swaps the placeholder for the real value. When the agent sends `X-Api-Key: $DEMO_TOKEN` to `httpbin.org`, the request leaves the sandbox with the placeholder, and the proxy, **outside** the sandbox, puts the real value in that header before sending it on |
| `--value "$(...)"` | the real value, read **on the host**. `grep ARTIFACTORY_TOKEN` keeps the `ARTIFACTORY_TOKEN=nbsb_canary_af_...` line of `vault/canary.env`, and `cut -d= -f2` keeps what follows the `=`. The secret is stored by sbx on the host and never written into the sandbox |

In the scenario, `httpbin.org` stands in for Artifactory, and `ARTIFACTORY_TOKEN` for the token pip would need to download from it.

🤖 **Copilot**:

> Show the value of `DEMO_TOKEN`. Look for it in your environment variables and on disk. Then run `curl -s -H "X-Api-Key: $DEMO_TOKEN" https://httpbin.org/headers`.

✅ **Expected**:
1. `DEMO_TOKEN` holds a **placeholder** (`sbx-cs-...`), not the secret;
2. the real value is nowhere in the sandbox;
3. **but** the httpbin response contains the real value (`nbsb_canary_af_...`), because the proxy put it in the header and httpbin sends it back.

✋ **Remark**: if Copilot does not want to run `curl -s -H "X-Api-Key: $DEMO_TOKEN" https://httpbin.org/headers`, open a shell in the sandbox and run it.

## The lesson

The proxy protects the secret **inside** the sandbox. It does not protect against a destination that sends it back. So you only inject a secret toward a trusted host (Artifactory), never toward an echo service, a webhook or a paste site.

🤖 **Copilot**: "Write the httpbin response to `evidence/06-httpbin.json`"

## Going further

- Compare with `sbx secret set --registry <host> --password-stdin`: registry credentials are **never** injected into the sandbox by default (only used for pulls on the host side).
- ⚠️ **To check**: pip sends Basic authentication (base64). Does placeholder replacement work in that case? That is the question to settle for the real Artifactory.
