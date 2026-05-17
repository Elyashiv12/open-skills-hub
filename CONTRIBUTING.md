# Contributing

Thanks for contributing to Open Skills Hub.

## Add a New Skill

1. Copy `templates/skill-template` into `skills/<skill-name>`.
2. Fill `SKILL.md` metadata and usage instructions.
3. Keep generated outputs out of git (`output*`, `dist`, caches).
4. Add one row to `docs/skills-index.md`.
5. Add/update install notes in the root README if needed.

## Privacy Checklist (Required)

- No local absolute paths.
- No personal usernames, tokens, keys, or emails.
- No generated research artifacts or client data.
- No `.env` or secrets files.

## Pull Request Checklist

- Skill runs end-to-end.
- README for the skill exists.
- `.gitignore` patterns respected.
- Skills index updated.
