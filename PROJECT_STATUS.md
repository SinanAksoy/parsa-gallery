# Project status and handoff

Last handoff: 2026-11-29.

## Current state

Phases 0 and 1 are complete on the local self-hosted branch. The native FastAPI runtime serves health, sessions and default content. It uses SQLite and private local account provisioning. The root frontend remains the legacy reference. Production data, deployment, TLS, backups and migration have not been inspected or changed.

## Next action

Start Phase 2 with draft/slot migrations and owner-only edition operations. Test 19/20 rejection, 20/20 atomic publication, draft and media visibility, and filesystem cleanup using temporary storage.

## Open decisions
- Final gallery photographs and visual approval of the theme during frontend integration.
- Domain/HTTPS, backup destination and migration scope.
- Account provisioning/reset strategy for existing Supabase friends, comment moderation and any desired deviations from working UI assumptions (one upload per tagged photo, one draft, per-photo comment toggle).

## Session log
- 2026-11-29: Handoff baseline documented. Subsequent agents should append dated, concise implementation/test entries and identify unresolved blockers. Never include credentials or private personal data.

### Phase 0 — 2026-11-29
- Clean self-hosted at 36e39a7 matched origin (git ls-remote). No existing test suite. node --check app.js and node --check cloud.js passed. Expanded ignore rules for private data and build products.
- Verified non-root parsa, Ubuntu 24.04.5, 1 CPU, 1.9 GiB RAM, 44 GiB free, Python 3.12.3, SQLite 3.45.1, Git 2.43.0 and Node 24.22.3. uv absent from PATH. No production access or migration.
- index.html loads the SDK/config and cloud.js exposes ParsaCloud. app.js renders the entry, timeline, detail, draft and content views, and also has simulated sign-in, localStorage and IndexedDB paths. Phase 4 must replace sign-in/session restoration, load, edition/slot, tag, comment, attachment and content operations together. Keep theme.json, styles and existing workflows. Native Phase 1 serves API only.
- Next: isolated native schema, account provisioning and session API.

### Phase 1 foundation — 2026-11-29
Phase 0 commit: 5cb00ba. Installed uv 0.13.10 in a temporary user directory, resolved uv.lock and synced a project virtual environment. Added the first numbered SQL migration, SQLAlchemy connections with foreign keys, WAL and five-second busy timeout, persistent category/copy defaults, private external storage and interactive account provisioning. No accounts or runtime data created outside isolated tests. .venv/bin/python -m pytest -q: 2 passed, covering reopen/migrate, unique owner/email, Argon2id, seed data and directory restrictions. Next: session API, request protections and direct authorization tests.

### Phase 1 sessions and acceptance — 2026-11-29
- Foundation commit: 7d27805. Implemented health, session bootstrap, account login, visitor entry, logout, authenticated content reads and reusable owner authorization. Both entry paths use server-issued sessions. Native runtime serves no legacy static files or Supabase adapter.
- uv run --locked pytest -q: 7 passed on isolated databases. Verified role/password rejection, visitor privilege denial, CSRF bootstrap/enforcement, cookie flags, hashed session storage, rotation, logout, expiry, independent clients/app instances, bounded payloads and login throttling. Starlette emits one development-only deprecation warning for its httpx TestClient backend.
- Interactive CLI and real loopback Uvicorn smoke check passed using an ephemeral database: provisioned a test owner, read health/session and logged in with its generated password (HTTP 200). Server stopped. node --check app.js and node --check cloud.js passed. No real data or accounts used.
- Local commits use per-command Codex attribution because this checkout had no configured Git author. No push or deployment. Next: Phase 2 edition/media schema, lifecycle and publication tests. Browser integration and production proxy/TLS remain later gates.

### Theme reference — 2026-11-29
The owner supplied `assets_uploaded/background-theme.jpeg` (1600 × 900 JPEG) for the future main theme. It is a design asset for Phase 4. The current frontend still uses its existing theme.

### Droplet recheck and image processing — 2026-11-29

- Verified DigitalOcean host `parsa`, non-root user `parsa`, Ubuntu 24.04.5 LTS, one CPU, 1.9 GiB RAM, 44 GiB free, Python 3.12.3, SQLite 3.45.1, Git 2.43.0, Node 24.22.3 and temporary user-local uv 0.13.10.
- Fetch revealed divergent Phase 1 histories from `36e39a7`. The local numbered-SQL foundation at `9e01121` and GitHub's Alembic foundation at `fd08689` use different schema and session contracts. No fast-forward was possible. On the Droplet, `uv run --locked pytest -q` passed all 7 local baseline tests (one TestClient deprecation warning); the same locked run in a disposable archive of the remote tip passed all 10 remote tests.
- Theme reference committed at `f58f385`. Added bounded image ingestion and WebP derivatives for the edition API. `uv run --locked pytest -q tests/test_images.py` passed 6 tests across JPEG, PNG, WebP and AVIF, orientation and metadata handling, invalid input, dimensions and streamed byte limits.
