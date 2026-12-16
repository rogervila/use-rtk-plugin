# Repository Instructions

## Versioning

All host plugin manifests and marketplace manifests share a single `X.Y.Z` semantic version:

- `.antigravity-plugin/plugin.json`
- `.claude-plugin/plugin.json`
- `.claude-plugin/marketplace.json` (both top-level `version` and `plugins[0].version`)
- `.codex-plugin/plugin.json`
- `.agents/plugins/marketplace.json` (both top-level `version` and `plugins[0].version`)
- `.cursor-plugin/plugin.json`
- `.plugin/plugin.json`
- `integrations/gemini/gemini-extension.json`

Note: `hooks/cursor.json` and `hooks/copilot.json` use `"version": 1` for the host hook schema; do not bump those.

When implementing a fix or feature that changes plugin behavior, hooks, manifests, or packaging:

- Bug fix: `python3 -B scripts/bump-version.py patch`
- New feature (backwards-compatible): `python3 -B scripts/bump-version.py minor`
- Breaking change: `python3 -B scripts/bump-version.py major`

Do not edit manifest versions individually by hand; always use `scripts/bump-version.py` so every plugin and marketplace manifest stays in sync.

## Verification

Run these checks after changes:

```sh
python3 -B scripts/bump-version.py --check
claude plugin validate --strict .claude-plugin/plugin.json
claude plugin validate --strict .claude-plugin/marketplace.json
python3 -B -m unittest discover -s tests -v
```
