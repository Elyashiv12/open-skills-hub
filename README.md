# Open Skills Hub

A public collection of ready-to-use AI skills for Codex and Claude Code.

## Skills

| Skill | Description | Path |
|---|---|---|
| reddit-problem-discovery | Reddit market/problem discovery pipeline with query optimization, intent scoring, and curation workflows. | skills/reddit-problem-discovery |

See full index: `docs/skills-index.md`

## Quick Install (Local)

### Codex

```powershell
cd skills/reddit-problem-discovery/scripts
.\install_codex.ps1
```

### Claude Code

```powershell
cd skills/reddit-problem-discovery/scripts
.\install_claude_code.ps1
```

## Security and Privacy

- This repo should not include generated research outputs, raw data exports, credentials, or local machine paths.
- Run skills against your own output directories.

## Add More Skills

- Use `templates/skill-template` as the base scaffold.
- Follow `CONTRIBUTING.md` before opening PRs.
