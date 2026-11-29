# Parsa's Gallery — self-hosted development

A minimal photography gallery with dated 20-photo editions, owner-managed content, tagged friends and named visitors. This branch is for the migration to a single DigitalOcean Droplet running FastAPI, SQLite and filesystem-backed media. GitHub remains source control.

## Start here

- [AGENTS.md](AGENTS.md) — mandatory project context and development instructions for Codex and other agents.
- [REQUIREMENTS.md](REQUIREMENTS.md) — product rules, role permissions and design requirements.
- [ARCHITECTURE.md](ARCHITECTURE.md) — technical design, security and deployment decisions.
- [ROADMAP.md](ROADMAP.md) — implementation phases and acceptance tests.
- [PROJECT_STATUS.md](PROJECT_STATUS.md) — actual status, open decisions and the next task.

Read the status file before assuming any functionality has been implemented. The current root frontend is the existing gallery reference; its Supabase adapter remains legacy code until replaced. The Python backend currently implements health, provisioning and sessions. Frontend integration is scheduled for Phase 4.

## Continue development

From the repository root on the Droplet, use the self-hosted branch and launch Codex. Read AGENTS.md and its referenced documents first. Use isolated test data until the owner approves deployment. Update PROJECT_STATUS.md as work progresses.

For a local backend smoke test, use an isolated data directory outside this checkout. From the repository root run:

```sh
uv sync --locked
uv run --locked python -m pytest -q
export GALLERY_DATA_DIR="$(mktemp -d)"
uv run --locked python -m backend.manage migrate
uv run --locked uvicorn backend.api:create_app --factory --host 127.0.0.1
```

Open `http://127.0.0.1:8000/api/health` for the status check. This serves the API only. From a shell with the same data directory selected, `uv run --locked python -m backend.manage create-account owner` (or `friend`) prompts for email, display name and a hidden password. Use disposable credentials for development. Session tests use an HTTPS client because the session cookie requires HTTPS. A persistent installation needs a dedicated private data directory and the deployment steps in the roadmap.

The previous GitHub Pages + Supabase implementation remains on [main](https://github.com/SinanAksoy/parsa-gallery/tree/main). Do not modify or retire it during development without approval. Its historical setup notes are retained on that branch.

## Security

This repository is public. Never commit real passwords, API secrets, database files, uploads, private emails or backups. Do not expose the simulated local login as production authentication.
