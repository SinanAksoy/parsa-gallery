# Parsa's Gallery — self-hosted development

A minimal photography gallery with dated 20-photo editions, owner-managed content, tagged friends and named visitors. This branch is for the migration to a single DigitalOcean Droplet running FastAPI, SQLite and filesystem-backed media. GitHub remains source control.

## Start here

- [AGENTS.md](AGENTS.md) — mandatory project context and development instructions for Codex and other agents.
- [REQUIREMENTS.md](REQUIREMENTS.md) — product rules, role permissions and design requirements.
- [ARCHITECTURE.md](ARCHITECTURE.md) — technical design, security and deployment decisions.
- [ROADMAP.md](ROADMAP.md) — implementation phases and acceptance tests.
- [PROJECT_STATUS.md](PROJECT_STATUS.md) — actual status, open decisions and the next task.

Read the status file before assuming any functionality has been implemented. The current root frontend is the existing gallery reference; its Supabase adapter remains legacy code until replaced. The native API on this Droplet branch supports account provisioning, sessions, editions, private media, friend tags and attachments, comments, and owner-edited content.

## Continue development

From the repository root on the Droplet, use the self-hosted branch and launch Codex. Read AGENTS.md and its referenced documents first. Use isolated test data until the owner approves deployment. Update PROJECT_STATUS.md as work progresses.

The previous GitHub Pages + Supabase implementation remains on [main](https://github.com/SinanAksoy/parsa-gallery/tree/main). Do not modify or retire it during development without approval. Its historical setup notes are retained on that branch.

## Security

This repository is public. Never commit real passwords, API secrets, database files, uploads, private emails or backups. Do not expose the simulated local login as production authentication.


## Run the native backend locally

From the repository root, use Python 3.12 and uv. For a disposable development database:

```sh
uv sync --locked
uv run --locked pytest -q
export GALLERY_DATA_DIR="$(mktemp -d)"
uv run --locked python -m backend.accounts owner
uv run --locked python -m backend.accounts friend
uv run --locked uvicorn backend.api:create_app --factory --host 127.0.0.1 --no-proxy-headers
```

Each provisioning command prompts for email, display name and password. For persistence, set GALLERY_DATA_DIR to the same private directory outside the checkout on each run. The process creates the directory if needed. Startup and provisioning apply pending migrations. The database starts without accounts.

GET /api/health checks database access. GET /api/session returns the current identity (or null) and a CSRF value. Keep the response cookie and pass the value in X-CSRF-Token on every mutation. Send JSON with role, email and password to /api/auth/login, or name to /api/auth/visitor. Each successful entry returns the new CSRF value. POST /api/auth/logout revokes the session. Signed-in clients can read GET /api/content. Session cookies require a secure context. Browser integration is scheduled for Phase 4.

Signed-in clients can read `GET /api/gallery`. The owner can create and resume a draft, upload its slots, publish, replace a historical image and delete an edition. The Phase 2 section of ARCHITECTURE.md documents the request bodies, slot numbering and media limits. See the Phase 3 section for social routes, private tag fields and the per-photo permissions returned by the gallery API.
