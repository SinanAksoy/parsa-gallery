# Implementation roadmap and acceptance gates

All phases below are planned, unless PROJECT_STATUS.md or verified code/tests show otherwise. Deliver incrementally on self-hosted; no cutover without owner approval.

## Phase 0 — baseline and handoff
- Confirm branch, inspect root frontend and existing Supabase adapter, and check actual host OS, available disk/RAM, Python/uv and Git status.
- Capture the existing behavior and identify UI/backend integration points. Preserve the design and working features.
- Establish .gitignore for secrets, databases, media, backups and local build artifacts; commit only code/config templates.
- Record tests and current status. Do not import or modify production data.
Gate: requirements are understood, legacy deployment unaffected, environment verified.

## Phase 1 — backend foundation and account provisioning
- Create pyproject.toml, lockfile, backend structure, schema/migrations and isolated test configuration.
- Implement session/auth flow for one owner, provisioned friends and named visitors, with password hashing, rate limits, CSRF, role checks and private provisioning CLI.
- Implement health endpoint, default categories/content and persistent database. Reject simulated login in the self-hosted runtime.
Gate: owner/friend real credentials work; wrong credentials or wrong role fail; visitor cannot acquire privileged role; no secrets in client or Git; tests pass on a fresh DB.

## Phase 2 — editions and media
- Implement owner-only draft creation/editing and 10/5/5 slot uploads, valid images and thumbnails.
- Enforce unique slots and atomic publish (all 20 valid slots), hide drafts and their media from visitors, support timeline, replace/delete and cleanup.
- Test persistence across refresh, separate browser sessions and process restart; test invalid/oversized images and path traversal attempts.
Gate: 19/20 publish rejected by API, 20/20 accepted, category constraints hold, independent clients see same published edition, historical replacement/delete behaves as specified.

## Phase 3 — social features and content
- Implement private name/email tagging, tagged-friend comment/upload limits, public commenting where allowed, toggles, and owner-managed text.
- Test permissions with owner, tagged/untagged friend and visitor, including direct API calls. Prevent duplicate friend upload even on concurrent requests. Verify no private email appears in public responses.
- Add meaningful error feedback, visitor comment rate controls and agreed moderation path.
Gate: full permission matrix in REQUIREMENTS.md passes, with database-level uniqueness/atomicity tests as appropriate.

## Public trial decision — 2026-11-29

The owner authorized incremental public HTTPS trials at parsa-rahbari.com beginning with the first working frontend. Bring Caddy, trusted HTTPS, the systemd runtime, loopback proxy and private persistent storage forward from Phase 5. Publish and verify the visitor slice first, then publish tested owner and friend workflows to the same URL. An empty edition timeline is approved until the owner supplies photographs cleared for public display. The GitHub Pages/Supabase site remains the fallback. Final cutover, real data migration and retirement still require separate approval.

## Phase 4 — frontend integration and review
- Wire same-origin REST adapter into existing frontend. Remove Supabase SDK/runtime configuration and local-only mutation fallbacks from self-hosted build.
- Retain existing visual design, landing, gallery timeline, editor, lightbox, minimal copy, responsive behavior and reduced-motion preferences. Make configuration persistent and centralized.
- Review with owner on iPad Safari and desktop; verify cross-device visibility, refresh and sign-out. Test error states without exposing sensitive internals.
Gate: complete end-to-end flows validated against actual backend and a separate browser.

## Phase 5 — deployment readiness
- Configure dedicated runtime identity, persistent directories, migration command, systemd service and loopback-only Uvicorn.
- Confirm domain/DNS and TLS with user; configure Caddy. Check firewall and SSH access without lockout. Set secure cookies, CSRF and rate limits for production.
- Implement database/media backup and verify restore to an isolated location; monitor disk and health. Document install, update, rollback, account provisioning and backup/restore.
Gate: HTTPS works, service restarts automatically, data persists after restart/reboot, backups restore, security tests pass. Do not expose credentials on plain HTTP.

## Phase 6 — optional data migration and cutover
- Ask owner which Supabase or browser-local editions to preserve; use approved export/import procedure. Validate media counts, dates, comments, tags, account mappings and backups before switching.
- Obtain explicit owner approval for production URL/cutover and any retirement of the old system. Preserve legacy service/data until verified.
Gate: owner accepts the new gallery; rollback path documented and tested; no external backend dependency for new runtime.

## After each phase
Update PROJECT_STATUS.md with actual commit, completed work, test command/output summary, remaining issues and next step. Record design changes in REQUIREMENTS.md or ARCHITECTURE.md rather than relying on conversation history.
