# Parsa's Gallery — self-hosted development

A minimal photography gallery with dated 20-photo editions, owner-managed content, tagged friends and named visitors. This branch is for the migration to a single DigitalOcean Droplet running FastAPI, SQLite and filesystem-backed media. GitHub remains source control.

## Start here

- [AGENTS.md](AGENTS.md) — mandatory project context and development instructions for Codex and other agents.
- [REQUIREMENTS.md](REQUIREMENTS.md) — product rules, role permissions and design requirements.
- [ARCHITECTURE.md](ARCHITECTURE.md) — technical design, security and deployment decisions.
- [ROADMAP.md](ROADMAP.md) — implementation phases and acceptance tests.
- [PROJECT_STATUS.md](PROJECT_STATUS.md) — actual status, open decisions and the next task.

## Public HTTPS trial

Open the [self-hosted gallery](https://parsa-rahbari.com/), choose Visitor, and enter a name. The vanilla frontend uses the same-origin API, server sessions and per-photo permissions. The gallery starts empty. The [previous gallery](https://sinanaksoy.github.io/parsa-gallery/) remains available as a fallback.

To create the owner account, run the following in a private Droplet terminal. It prompts for email, display name and a hidden password. Use the same command with `friend` to provision a friend account.

```sh
cd /opt/parsa-gallery/releases/current
sudo -u parsa-gallery env GALLERY_DATA_DIR=/var/lib/parsa-gallery .venv/bin/python -m backend.accounts owner
```

Sign in as Gallery owner, choose **New edition**, select a date and choose **Create draft**. Fill 10 Friends, 5 Interactions and 5 Everything else slots with photographs approved for public display. Choose **Continue edition** to resume a saved draft. **Publish edition** adds the complete edition to the timeline.

## Trial operations

On the target Ubuntu host, `sudo bash deploy/install-trial` installs Caddy and the system services. It configures the apex and www redirect, the dedicated runtime user, and the HTTP/HTTPS UFW rules if UFW is active. Run it from the repository root. Once installed, `deploy/publish` as `parsa` stages the current committed `self-hosted` revision and its locked environment, switches the release symlink, and signals systemd to restart the loopback API. The command expects uv on PATH or an absolute path in `UV_BIN`.

Use `systemctl status caddy parsa-gallery parsa-gallery-release.path` and `curl --fail https://parsa-rahbari.com/api/health` to check a release. Prior releases are retained under /opt/parsa-gallery/releases. Production data lives under /var/lib/parsa-gallery. Phase 5 retains backup, restore and recovery acceptance.

## Browser verification

The fixture harness starts a temporary loopback server and generates its own accounts and photographs outside the checkout. From the repository root, use a Chromium-capable test host:

```sh
npm ci --prefix tests/browser
(cd tests/browser && npx playwright install chromium)
PYTHONPATH=. uv run --locked python tests/browser/run.py
```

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

GET /api/health checks database access. GET /api/session returns the current identity (or null) and a CSRF value. Keep the response cookie and pass the value in X-CSRF-Token on every mutation. Send JSON with role, email and password to /api/auth/login, or name to /api/auth/visitor. Each successful entry returns the new CSRF value. POST /api/auth/logout revokes the session. Signed-in clients can read GET /api/content. Session cookies require a secure context. The public trial frontend uses this session flow.

Signed-in clients can read `GET /api/gallery`. The owner can create and resume a draft, upload its slots, publish, replace a historical image and delete an edition. The Phase 2 section of ARCHITECTURE.md documents the request bodies, slot numbering and media limits. See the Phase 3 section for social routes, private tag fields and the per-photo permissions returned by the gallery API.
