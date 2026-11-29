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

## Completed in this handoff
Product requirements, architecture decisions, staged acceptance criteria, and agent instructions documented for continuity across ChatGPT models/conversations and Codex sessions.

## Not completed / not verified
No self-hosted FastAPI code, SQLite migrations, server-side login or media adapter has been implemented or tested as part of this handoff. No remote SSH access has been established for this chat. No production domain, TLS, service, backup/restore, data migration or cutover verified. Existing live GitHub Pages/Supabase deployment remains untouched.

## Next action
Sync local self-hosted branch with origin/self-hosted (check for uncommitted work first, fast-forward only). Launch Codex from repository root, read AGENTS.md and referenced files, inspect environment and source, begin Phase 0 then Phase 1. Build and test locally before changing production configuration. Update this file with factual status after each task.

## Open decisions
- Real photo sources and sample_theme.jpg reference; no final theme approval yet.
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
