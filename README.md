# Parsa's Gallery — self-hosted development

A minimal photography gallery with dated 20-photo editions, owner-managed content, tagged friends and named visitors. This branch is for the migration to a single DigitalOcean Droplet running FastAPI, SQLite and filesystem-backed media. GitHub remains source control.

## Start here

- [AGENTS.md](AGENTS.md) — mandatory project context and development instructions for Codex and other agents.
- [REQUIREMENTS.md](REQUIREMENTS.md) — product rules, role permissions and design requirements.
- [ARCHITECTURE.md](ARCHITECTURE.md) — technical design, security and deployment decisions.
- [ROADMAP.md](ROADMAP.md) — implementation phases and acceptance tests.
- [PROJECT_STATUS.md](PROJECT_STATUS.md) — actual status, open decisions and the next task.

Read the status file before assuming any functionality has been implemented. The current root frontend is the existing gallery reference; its Supabase adapter remains legacy code until replaced. The new backend is planned, not yet implemented as of the initial handoff.

## Continue development

From the repository root on the Droplet, use the self-hosted branch and launch Codex. Read AGENTS.md and its referenced documents first. Use isolated test data until the owner approves deployment. Update PROJECT_STATUS.md as work progresses.

The previous GitHub Pages + Supabase implementation remains on [main](https://github.com/SinanAksoy/parsa-gallery/tree/main). Do not modify or retire it during development without approval. Its historical setup notes are retained on that branch.

## Security

This repository is public. Never commit real passwords, API secrets, database files, uploads, private emails or backups. Do not expose the simulated local login as production authentication.
