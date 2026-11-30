# Self-hosted architecture — decision record

## Current decision
Run the complete application on one DigitalOcean Droplet, hostname parsa. The user selected Basic Regular SSD, 1 vCPU, 2 GB RAM, 50 GB SSD, 2 TB included transfer, displayed as $12/month at purchase. Target OS Ubuntu 24.04 LTS x64. User reports system update, non-root parsa user, Node.js, Git, Codex login and local clone/branch setup completed. The 2026-11-29 Droplet session verified the host, user and toolchain (see PROJECT_STATUS.md).

Use GitHub as source control, not as production hosting. Keep existing main/GitHub Pages + Supabase as rollback during development.

## Components
- Native Linux, no Docker initially. uv manages the Python environment and reproducible dependency lock.
- Caddy terminates HTTPS and reverse-proxies to a loopback-only FastAPI/Uvicorn process. Serve static frontend on the same origin. No public development API port. The owner selected parsa-rahbari.com as the canonical hostname on 2026-11-29, with www redirecting to the apex. Both resolve to the Droplet. Verify trusted HTTPS on both names before accepting real credentials.
- FastAPI provides REST endpoints for sessions, gallery read/write, photo uploads, comments, tags, owner content and operational health. The root HTML, CSS and JavaScript use api.js for same-origin requests. Fonts and background tiles are served locally. GET /api/entry returns only the editable title and three entry labels before authentication.
- SQLite using SQLAlchemy 2.x and schema migrations (e.g. Alembic). Enable foreign keys on every connection; use WAL, short transactions, busy timeout. A single Uvicorn worker is appropriate initially. No external PostgreSQL/Redis required.
- Pillow generates optimized WebP display images and thumbnails; optional original retention is a proposed default, subject to disk usage and privacy. Strip EXIF/location metadata from public derivatives. Validate actual image bytes; reject invalid content and decompression bombs; cap bytes and decoded dimensions; use random server-generated IDs rather than client filenames. Do not expose originals or drafts by default.
- Argon2id password hashing; no plaintext stored passwords. Server-side opaque sessions in SQLite (store token hashes), expiration/revocation and secure HttpOnly SameSite cookies. Rotate at login; secure cookies for HTTPS. Enforce CSRF for mutations (including upload), rate limits on login and visitor comments, input limits, and role/ownership checks. Visitors get name-only guest sessions. No public registration. Keep account provisioning CLI private; creds.json is optional one-time input, outside the repo with restrictive permissions.
- Native systemd service with dedicated unprivileged runtime identity. Logs via journald; bounded logs and disk monitoring. Development user parsa is distinct from service identity where practical. Avoid running Codex or app as root.

## Public trial layout

Development uses ~/projects/parsa-gallery on self-hosted. The public trial deploys a committed revision to /opt/parsa-gallery/releases/{commit} with its own locked Python environment. Caddy serves only its public/ directory, containing the allowlisted HTML, JavaScript, CSS, theme tokens, fonts and two WebP backgrounds. API and media requests proxy to 127.0.0.1:8766. The current symlink selects a release. A systemd path unit restarts the dedicated API service after activation. Uvicorn trusts forwarded addresses from the loopback proxy only.

The system service creates /var/lib/parsa-gallery with mode 0700 owned by parsa-gallery. It holds gallery.db and private images/ derivatives independently of code updates. Caddy manages the apex and www certificates; www redirects to the apex with the request URI. Backup destination and recovery procedures remain Phase 5 work.

Never mount all of /var/lib as static content. Serve media by ID through access-controlled routing or equivalent: public derivatives only for published photos/attachments, private access for owner drafts. Do not commit persistent data or secrets. Provide placeholders and ignore patterns as needed.

## Data model
Proposed relational entities:
- users: unique normalized email, display name, owner/friend role, password hash, active flag; enforce at most one owner.
- sessions: opaque token hash, role/user or visitor name, expiry; guest sessions do not grant account privileges.
- categories: stable key, editable title, fixed capacity.
- site_content: persisted copy/config values.
- editions: id, unique edition date, draft/published status, timestamps; at most one draft.
- photos: edition FK, category, slot index, media references, comments enabled; unique (edition, category, slot); enforce bounds.
- photo_tags: photo FK, private normalized email, display name, optional account relation; unique (photo, email).
- comments: photo FK, author/user or visitor identity, display name, text, timestamps.
- friend_uploads: photo FK, friend FK, media reference; unique (photo, friend), server authorization based on matching tag.

Use cascade deletes or equivalent for logical child records. Publication validates completeness atomically, including category capacities. Historical replacement clears dependent records atomically. Media writes must be staged and validated before references become visible; failed transactions clean staged objects and deletions use a safe post-commit cleanup/reconciliation process. Verify referential integrity and avoid path traversal.

## REST contract outline (implemented routes detailed below)
Version or namespace APIs under /api. Keep consistent error responses and HTTP status codes. Possible endpoints:
- GET /api/health, GET /api/session, POST /api/auth/login, POST /api/auth/visitor, POST /api/auth/logout
- GET /api/gallery (public published data + authorized per-role fields; draft only for owner)
- POST /api/editions/draft; PATCH /api/editions/{id}; PUT /api/editions/{id}/slots/{category}/{slot}; POST /api/editions/{id}/publish; DELETE /api/editions/{id}
- PUT /api/photos/{id}/image; POST/DELETE /api/photos/{id}/tags; POST /api/photos/{id}/comments; PATCH /api/photos/{id}/comments-enabled; POST /api/photos/{id}/friend-upload
- GET/PATCH /api/content; GET /media/{id}/{variant}

Backend derives roles, IDs and ownership from session, not request claims. Never return private tag emails to visitors or unrelated friends. Use safe output rendering, strict MIME/content validation, no cross-origin credentials by default. Final route details may change to fit implementation; document actual OpenAPI contract.

## Migration and operations
No automatic migration is assumed. First inventory Supabase data and browser-local editions separately. If useful, export DB rows and referenced storage images with authorized private tooling, verify counts/checksums, import into a staging database and verify role/tag mapping. Do not assume Supabase password hashes are accessible or compatible; provision/reset accounts if necessary. Do not scrape browser storage or delete Supabase data. Keep old site live until explicit approval.

Back up SQLite with its online backup API (not a casual copy of a live WAL database) and referenced media as a consistent set. Use a documented quiesce/snapshot or manifest strategy and an off-Droplet backup destination; test restore. Provider snapshots may complement but do not replace verified recovery. Monitor disk capacity, free space, service health and failed authentication. Keep dependencies/OS updated.

Use HTTPS before public authentication, restrict SSH access, eventually replace root password login with keys after confirming access. Password SSH is the user's temporary setup choice. Do not change SSH/firewall remotely in a way that could lock the user out.

## Implemented Phase 1 decisions (2026-11-29)

The native entry point is the API-only backend.api:create_app factory. SQLAlchemy Core connections apply numbered SQL migrations under BEGIN IMMEDIATE, tracking the version in SQLite user_version. Initial migration seeds copy from content.json and the three fixed capacities. Migration 002 adds editions and photos. Migration 003 adds photo tags, comments and friend attachments. GALLERY_DATA_DIR selects private external storage.

The interactive backend.accounts CLI provisions accounts with hidden password entry. Email normalization is trim plus casefold. Account role and active state are read from users on authenticated requests. Opaque sessions expire after 12 hours. A separate host-only challenge cookie bootstraps CSRF before login. Successful entry rotates the session and CSRF value. Cookies are Secure, HttpOnly, SameSite=Strict with a __Host- prefix. SQLite limits each peer to 10 login attempts and 30 visitor entries per five-minute window. Phase 5 must configure trusted proxy addresses for per-client limits behind Caddy. JSON mutations use the 8 KiB length limit. Media PUTs count actual streamed bytes.

## Implemented Phase 2 decisions (2026-11-29, Droplet branch)

The owner creates a draft with `POST /api/editions/draft` and changes its date with `PATCH /api/editions/{id}`. Both take a JSON `date` in YYYY-MM-DD format. SQLite enforces a unique date, a single active draft and one photo per valid category/slot. `PUT /api/editions/{id}/slots/{category}/{slot}` takes the raw photograph as the request body, with one-based slots and the existing 10/5/5 capacities. Every mutation requires the session CSRF header and owner authorization.

A single upload per application instance is processed at a time. Pillow decodes still JPEG, PNG, WebP and AVIF images with limits of 18 MiB, 32 million pixels and 16,384 pixels per side. The backend applies orientation and stores only metadata-free WebP display and thumbnail files (maximum edges 2048 and 384) under the private data directory. Clients receive media URLs keyed by random IDs.

`POST /api/editions/{id}/publish` holds the SQLite writer lock while it verifies all 20 occupied slots and both files' SHA-256 hashes and changes the edition status. `GET /api/gallery` returns published editions newest first and the active draft to the owner. Its category arrays have fixed lengths with null entries for empty draft positions. `GET /media/{key}/{display|thumb}` resolves visibility against the current edition and session.

`PUT /api/photos/{id}/image` preserves the slot and comment setting. A published replacement gets a new photo ID. Social rows reference the photo ID with cascading deletion. Draft replacements retain the ID. `DELETE /api/editions/{id}` cascades to its photos. The frontend must confirm a historical replacement or edition deletion before calling the API in Phase 4.

Uploads sync both derivatives and their directory before committing the new references. Replacement and deletion reclaim retired files after commit under the SQLite writer lock and only after checking live references. Startup retries cleanup of unreferenced, application-named derivatives. Migration 003's photo_media view includes both gallery slots and friend attachments in this check.

## Implemented Phase 3 API

All mutations require a session and its `X-CSRF-Token`. Gallery reads use one SQLite snapshot for editions, permissions and social records. `GET /api/gallery` includes top-level `permissions.canManageEditions` and `canEditContent`. Each occupied slot includes `permissions` with `canComment`, `canAttach`, `canManageTags`, `canToggleComments` and `canReplaceImage`. These flags describe authorization at read time. The write handlers check the same photo rules again within the write transaction.

| Request | Behavior |
| --- | --- |
| POST /api/photos/{id}/tags | Owner adds a Friends tag with JSON name and email. Returns the tag ID. Works on drafts and published photos, including before provisioning a friend. |
| PUT or DELETE /api/photos/{id}/tags/{tag_id} | Owner updates the name/email pair or removes that tag. Tag changes take effect on the next request and preserve existing contributions. |
| POST /api/photos/{id}/comments | Accepts JSON text (1–1000 characters after trimming). Returns the comment ID. The server supplies the author from the session. |
| PATCH /api/photos/{id}/comments-enabled | Owner supplies JSON enabled (boolean) for an Everything else photo. Disabling future comments preserves existing ones. |
| POST /api/photos/{id}/friend-upload | Accepts raw image bytes under the same limits as slot uploads. Returns display and thumbnail URLs. The database enforces one attachment per photo and authenticated friend. |
| PATCH /api/content | Owner submits any subset of title, footer, entryOwner, entryFriend, entryVisitor and categories. The categories object maps existing keys to new labels. Changes commit together. |

Photo records include `tags`, `comments` and `friendUploads`. Non-owner tags contain only a display name. Owners also receive the tag ID and private email. Account matching uses the same email normalization as provisioning. A supplementary photo uses the parent photo's publication status for media access. Owner replacement of a published photo or deletion of its edition cascades to tags, comments and attachments. File cleanup checks every surviving gallery and attachment reference.

Eligible comments appear immediately in the development backend. Visitor comments have a separate SQLite limit of 10 accepted comments per peer address per five-minute window, shared across visitor sessions and photos. Trusted-proxy configuration belongs to Phase 5. The owner still needs to choose the production moderation workflow, including whether to review comments before publication and who may hide or remove them.
