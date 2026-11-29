# Project status and handoff

Last handoff: 2026-11-29.

## Verified in GitHub
Repository: https://github.com/SinanAksoy/parsa-gallery
- main contains the existing static gallery (index.html, app.js, styles.css, theme.json, content.json), Supabase adapter cloud.js, public config, Supabase schema and setup docs, and connection-check.html.
- Existing main README contains historical prototype/setup notes; do not treat its outdated backend status as authoritative for the self-hosted branch.
- A remote self-hosted branch was created from main for this migration. The current handoff documents belong here. No application changes or production database changes are part of this handoff.

## User-reported status
- Existing gallery was reviewed: deleting editions and uploading photos worked initially in local mode. Supabase connection was later restored after a pause. Current contents of Supabase and its authentication records are not independently verified.
- DigitalOcean Droplet selected: 1 vCPU, 2 GB RAM, 50 GB SSD, 2 TB transfer, Regular SSD, hostname parsa.
- User reports Ubuntu update, non-root parsa account with sudo, Git/Node.js/Codex installation and authentication, repository cloned into ~/projects/parsa-gallery, local self-hosted branch created. Host state has not been independently inspected here.
- Temporary SSH password authentication was explicitly chosen by user. No credentials are recorded in this repository.

## Initial handoff
Product requirements, architecture decisions, staged acceptance criteria, and agent instructions documented for continuity across ChatGPT models/conversations and Codex sessions.

## Current implementation

Phase 0 repository checks and the Phase 1 API foundation are on `self-hosted`. Commit `c24dac8` records the repository baseline. Commit `4a97e9c` adds the uv-locked FastAPI backend, an Alembic migration on SQLAlchemy/SQLite WAL, default categories and site copy, private account provisioning and authenticated/visitor sessions. No real accounts or photographs were provisioned. The backend serves API routes only. The existing root frontend still uses the legacy adapter or local prototype mode.

## Verification

- `uv sync --locked` and `uv lock --check` resolve the locked environment. `uv run --locked python -m pytest -q` passed all 10 tests on Python 3.12 in the development workspace, using temporary databases. Coverage includes migration replay, owner and email uniqueness, CLI provisioning, both credentialed roles, denied role claims, named visitors, CSRF, input limits, token rotation, revocation, expiration, inactive users, persistence across app instances and login throttling.
- Ran the actual management migration in a fresh temporary directory, launched Uvicorn on loopback and received HTTP 200 with `{"status":"ok"}` from `/api/health`. Stopped the test server afterwards.
- Actual Droplet environment, TLS, service installation and live browser integration remain unverified. No production deployment or data migration has taken place.

## Next action

On the Droplet as `parsa`, inspect `git status --short --branch` in the existing checkout, fast-forward a clean `self-hosted` branch, verify the host environment and repeat the locked tests with disposable data. Then start Phase 2 with the owner-only draft and slot model. The first media/publication gate is rejection at 19 valid slots and atomic publication at 20 with the required 10/5/5 split. Keep the live site available during development.

## Open decisions
- Real photo sources and sample_theme.jpg reference; no final theme approval yet.
- Domain/HTTPS, backup destination and migration scope.
- Account provisioning/reset strategy for existing Supabase friends, comment moderation and any desired deviations from working UI assumptions (one upload per tagged photo, one draft, per-photo comment toggle).

## Session log
- 2026-11-29: Handoff baseline documented. Subsequent agents should append dated, concise implementation/test entries and identify unresolved blockers. Never include credentials or private personal data.
- 2026-11-29, Phase 0 repository baseline at `36e39a7`. A fresh `self-hosted` checkout matched the remote. No backend or test suite existed. Root `index.html` loads `config.js`, `cloud.js` and `app.js`. `window.ParsaCloud` is the integration point for sessions, gallery reads, editions, photos, comments, tags and content. The alternate local path uses browser storage, IndexedDB and simulated sign-in. In Phase 4 replace these paths with server sessions and per-photo permissions. `node --check` passed for all three scripts. Expanded ignore rules and checked representative private/runtime paths with `git check-ignore`. The isolated development workspace runs Debian 13, Python 3.12 and uv. Actual Droplet OS, disk, RAM, uv and checkout still need a local check there.
- 2026-11-29: Phase 1 backend and isolated verification completed at `4a97e9c`. Phase 2 and target-host verification are next.
