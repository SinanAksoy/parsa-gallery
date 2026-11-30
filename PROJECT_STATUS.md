# Project status and handoff

Last handoff: 2026-11-29.

## Current state

The native backend implements Phase 3 social permissions and editable content on top of the verified Phase 2 edition and media lifecycle. The root frontend remains the legacy reference. Production deployment, browser integration and data migration are pending.

The owner selected the Droplet implementation as the shared foundation on 2026-11-29. The local merge preserves the former GitHub tip `fd08689` in history and carries forward the numbered SQL migrations, session API and edition lifecycle from the Droplet. The old GitHub Alembic schema was used only in disposable verification.

## Next action

Phase 4 public trials are authorized. Publish the visitor frontend as soon as verified, followed by owner and friend workflows. Use only owner-approved public photographs. The owner registered the production domain parsa-rahbari.com. The apex and www DNS checks are complete. Bring the Caddy/systemd/HTTPS trial setup into Phase 4. The broader production-readiness and restore checks remain in Phase 5.

## Open decisions
- Final gallery photographs and visual approval of the theme during frontend integration.
- Initial Caddy/systemd deployment, HTTPS verification, backup destination and migration scope.
- Production comment moderation needs an owner decision: immediate publication with owner removal, or review before publication? Define who may hide or remove a comment. The development API currently publishes eligible comments immediately.
- Account provisioning/reset strategy for existing Supabase friends.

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

### Phase 2 edition and media gate — 2026-11-29

- Commits `260197c` and `b36b7f9` implement bounded photo derivatives, migration 002, resumable owner drafts, fixed slots, atomic publication, newest-first timeline, authorized media reads, historical replacement and edition deletion. The backend keeps WebP derivatives only. The future theme reference is independent of gallery edition data.
- `uv sync --locked`, `uv lock --check` and `uv run --locked python -m pytest -q` passed on the Droplet (18 tests, one TestClient deprecation warning). Fresh temporary databases and media directories covered 19/20 rejection, missing/damaged derivatives, 20/20 publication, concurrent publish, session and CSRF boundaries, failed writes, reference cleanup and reopening. `node --check` passed for app.js, cloud.js and config.js.
- Real loopback Uvicorn checks with generated fixtures verified newest-first ordering of two editions, visitor session and media reads across process restart using temporary HTTPS. A separate run upgraded an isolated database created by the actual `9e01121` code to revision 2, authenticated its existing test owner, published an edition, restarted the process and verified the gallery, thumbnail and SQLite foreign keys. Test servers were stopped.
- The native frontend connection, destructive-action confirmations against this API and social cascades with real social tables belong to Phases 4 and 3 respectively. No push, production installation, real data migration or cutover occurred.

### Branch reconciliation and visual check — 2026-11-29

- Reconciled the Droplet tip `57c5c53` and the previous GitHub tip `fd08689` with a merge that keeps both histories. Kept the owner-selected Droplet implementation and the additional Git ignore patterns from the GitHub work.
- Reran both locked suites on disposable data: 18 tests passed on the selected implementation (one TestClient warning), and 10 passed on a separate checkout of the historical GitHub implementation.
- The GitHub Pages landing document returned HTTP 200 and matched the checked-in reference HTML. Users can inspect that legacy design through Visitor. The native API has no gallery UI yet.
- The initial push required authentication. The reconciled commit `54c4277` was subsequently pushed and verified on GitHub's `self-hosted` branch.

### Domain and deployment inspection — 2026-11-29

- DigitalOcean interface metadata and the Droplet's public network interface agreed with Google's A answer for `parsa-rahbari.com`. Google returned a CNAME from `www.parsa-rahbari.com` to the apex with the same IPv4 answer. Neither name had an IPv6 address.
- Inspected listening sockets, installed packages, system and user service units, and project deployment paths. No gallery service or web server was active on the inspected host. The temporary loopback review instance had ended. Neither port 80 nor port 443 had a listener.
- HTTP and HTTPS requests to both names failed to connect. An OpenSSL probe with the apex hostname received a TCP refusal before TLS. There is no verified public gallery API endpoint or www redirect. The legacy GitHub Pages landing document returned HTTP 200 with trusted TLS.
- The requested canonical hostname is `parsa-rahbari.com`, with www redirecting to it. Serving that URL requires installing the planned Caddy and a persistent backend service. This shell's noninteractive sudo check requires a password.

### Phase 3 backend acceptance — 2026-11-29

- Implementation commit `373a360` adds migration 003, private owner tag management, category-specific comments, one supplementary image per tagged account per Friends photo, and atomic category-label and interface-copy updates. Gallery responses include server-derived action flags, comments, public tag names and attachment URLs.
- `uv lock --check` and `uv run --locked python -m pytest -q` passed on the Droplet with disposable databases and media (23 passed, one existing TestClient deprecation warning). Direct API tests covered all four actor cases, cross-category denials, tag changes and email privacy, comment toggles, visitor throttling across sessions, CSRF, copy persistence and invalid uploads.
- Two synchronized attachment attempts by the same friend on separate app instances yielded one HTTP 201 and one 409. Tested a second tagged friend and a second photo independently. Failed disk writes rolled back. Published replacement and edition deletion cascaded through all three social tables, retired inaccessible media and preserved a shared derivative until its last reference was removed.
- An isolated populated database created with `54c4277` upgraded from schema revision 2 to 3. Verified the published edition, all 20 prior photo IDs and media URLs, empty social data and SQLite foreign keys after the upgrade.
- Moderation remains an owner decision before production. The next implementation phase is frontend integration. Public hosting, Caddy and trusted HTTPS verification remain Phase 5.

### Phase 4 public trial authorization — 2026-11-29

The owner approved public trials on the new domain with the legacy site as fallback. The reference JPEG supplies the interface palette and landing artwork. There are no approved edition photographs in the checkout. The first slice uses real same-origin sessions and a persistent, initially empty gallery.

- Visitor slice `6bc8a81` went live behind Caddy with a trusted Let's Encrypt certificate. Fresh Chromium contexts at 1440×900 and 820×1180 verified named entry, the empty timeline, session persistence after refresh and sign-out. HTTPS www redirected to the apex and the public health endpoint returned HTTP 200.
- The next increment connects the owner editor and content settings. Isolated Chromium checks with generated private fixtures passed for incomplete-draft resume, 10/5/5 uploads, publish, visitor photo detail, and cancel/confirm on replacement and deletion.

### Responsive scrolling backgrounds — 2026-11-30

The owner supplied separate desktop (1672×941) and mobile (898×1752) WebP tiles. Both are served from the same origin. The background tracks the document vertically and the scrollable dialogs use local attachment. The public asset bundle now excludes the previous JPEG background. In an isolated Chromium browser, screenshot strips on both breakpoints changed on a partial scroll and matched exactly after one scaled tile. The editor and visitor workflow checks passed with the replacement artwork.
