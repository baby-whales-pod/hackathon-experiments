# 10: Cleanup

🖥️ **New terminal?** Set `NB` again first (see exercise 00): every host command in this exercise depends on it.

```bash
export NB=/Users/k33g/docker-working/hackathon-experiments/work/northbridge-poc-copilot   # adapt to your machine
# or, from the northbridge-poc-copilot folder:
# export NB="$(pwd)"
```

🖥️ **Host**: look before you delete.

```bash
sbx ls
sbx mcp ls
sbx secret ls
sbx policy ls
```

Then:

```bash
sbx rm --force nb-explore nb-analyst nb-kit nb-secret nb-reviewer   # also removes their secrets and local rules
sbx mcp rm northbridge
```

The global rules (`sbx policy init balanced`) are kept, and so is the `github` secret if you set one (exercise 00). Only remove them if you created them for the event. The Copilot OAuth logins disappear with the sandboxes. To also revoke them on the GitHub side: GitHub, **Settings > Applications > Authorized OAuth Apps**, GitHub Copilot CLI.

To reset everything at once (sandboxes, MCP server, generated files, data, and `workbench/` as it was at the start: `AGENTS.md`, `sbxenv.yaml`, `scripts/` and `kits/` are restored, added files are deleted), run `"$NB/reset.sh"`. It shows what it will do and asks for confirmation; `--seed 7` changes the seed, `--files-only` leaves sbx alone, `--yes` skips the confirmation, `--help` lists the options.

Or, by hand, to replay the hackathon from scratch:

```bash
cd "$NB"
rm -rf vault/audit vault/pending workbench/reports workbench/drafts workbench/evidence
python3 vault/generate_data.py --seed 42     # change the seed for another team
# no Python on the host: "$NB/bin/py" vault/generate_data.py --seed 42
```
