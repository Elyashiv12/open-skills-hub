# Open Skills Hub

A public collection of ready-to-use AI skills for Codex and Claude Code.

## Skills

| Skill | Description | Path |
|---|---|---|
| reddit-problem-discovery | Reddit market/problem discovery pipeline with query optimization, intent scoring, and curation workflows. | skills/reddit-problem-discovery |
| facebook-public-pain-research | Adaptive Facebook group-post and page research: generate, review and refine queries. | [Open skill](skills/facebook-public-pain-research/SKILL.md) |
| public-source-opportunity-scan | Topic-specific adaptive campaigns, offline evidence review and opt-in public search. | [Open skill](skills/public-source-opportunity-scan/SKILL.md) |

See full index: `docs/skills-index.md`

## Quick Install (Local)

Copy the desired whole skill directory into your agent project's skills directory. For the public-source scanner, start with its [offline quick start](skills/public-source-opportunity-scan/README.md). The scripts below are specific to the Reddit skill.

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
