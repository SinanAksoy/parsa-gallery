# Parsa's Gallery — product requirements

## Goal and scope
A small, real multi-user photography gallery, initially for one gallery owner. The gallery's public presentation is photographic and minimal rather than a social network. Self-hosting is the chosen replacement for the current GitHub Pages + Supabase deployment. The functional concept remains the same.

## Accounts and permissions
The landing page offers Gallery owner, Friends, and Visitor. Owner and friends use pre-provisioned email/password accounts; visitors enter a display name only, without an account or password. Role is derived from server-side identity, not from the selected button. Exactly one owner account is permitted. No public registration for owners or friends. Anyone can view published editions after entering through any of the three paths; draft material and management tools are owner-only.

| Operation | Owner | Tagged friend | Untagged friend | Named visitor |
| --- | --- | --- | --- | --- |
| View published photos and public tags | Yes | Yes | Yes | Yes |
| View/edit drafts, publish/delete editions | Yes | No | No | No |
| Replace a published owner photograph | Yes | No | No | No |
| Manage photo tags (name/email) | Yes | No | No | No |
| Comment on Friends photos | Yes* | Only where tagged | No | No |
| Attach one photo to Friends photo | No | Only where tagged | No | No |
| Comment on Interactions | Yes | Yes | Yes | Yes |
| Comment on Everything else | If enabled | If enabled | If enabled | If enabled |
| Upload photos to Interactions / Everything else (other than owner gallery slots) | No | No | No | No |
| Manage text and comment settings | Yes | No | No | No |

*Owner commenting on Friends was supported by the reviewed prototype and is retained as a working assumption.

A tag records the friend's display name and private email, with multiple friends per photograph supported. A tagged friend is matched against their authenticated, normalized email (or a securely linked account). Names are public, emails are not. Tags may be created before accounts are provisioned. Untagged friends have ordinary public interaction rights only.

## Edition timeline and fixed categories
- Each published edition has exactly 20 owner photographs: 10 Friends, 5 Interactions, 5 Everything else.
- Stable internal category keys are friends, interactions, everything. Display names are owner-editable; changing labels never changes category identity or slot capacity.
- Each edition has a calendar date, unique by date as in the existing application; order newest first. Published editions are immutable in membership except the owner's allowed replacement/delete operations.
- Owner prepares a new edition in a separate editor/view. Each category has exactly its assigned number of slots. Incomplete drafts may be saved and resumed. Only the owner sees drafts.
- Update gallery / Publish edition is enabled only when every slot contains a valid image; the server independently verifies all category counts and required slots in one transaction. Friend supplementary uploads never count toward the 20 slots.
- Publishing creates one new public timeline edition atomically; incomplete drafts must never appear as partial public editions.
- Owner may delete an entire historical edition after confirmation, removing its associated photos, comments, tags and attachments.
- Owner may replace an individual historical image. Existing comments, friend attachments and tags on that photograph are cleared as in the reviewed prototype, with explicit warning before replacement. The slot stays in place. Editing only the tags does not clear comments.
- Everything else has an owner-controlled comment toggle per photo, as in the current interface. Existing comments are not deleted merely by toggling it.

## Interactions
Friends: tagged friends can comment on their tagged photo and attach one supplementary image. The working interpretation is one supplementary image per authenticated tagged friend per gallery photograph, not one per edition or gallery. Public visitors see display names but not emails. Interactions: everyone can comment, no supplementary uploads. Everything else: everyone can comment only when enabled, no supplementary uploads. Enforce these rules for direct API calls, regardless of the UI. Display comments and permitted supplementary photographs in the photo detail view.

## Presentation and content management
- Site title: Parsa's Gallery. No subtitle, filler copy, demo/preview/no-login labels, or distracting decorative text. Functional labels and meaningful errors are allowed.
- Three-way landing, timeline, category selection, image detail, separate owner edition editor and owner content management.
- Keep the current dark design with restrained Persian geometric motifs and motion, respecting reduced-motion settings. Preserve responsive desktop/tablet/mobile layouts, especially Safari on iPad.
- theme.json is the configurable design-token source. On 2026-11-29 the owner supplied assets_uploaded/background-theme.jpeg as the reference for the site's future main theme. The sampled colors apply across the interface. On 2026-11-30 the owner supplied crimson-scroll-desktop.webp and crimson-scroll-mobile.webp as seamless, vertically scrolling backgrounds. The JPEG remains the palette reference.
- Maintain editable category labels and interface copy via an owner-only content editor, persisted centrally. content.json is default configuration, not authoritative shared runtime state. Keep new user-facing copy centralized where practical.
- Use genuine user-supplied photographs when available; do not fabricate final gallery content. Any test/seed images must be confined to development or explicitly approved.

## Persistence and operation
Changes are shared across browsers and devices. Refreshing, restarting services or rebooting must preserve published and draft data. Images and database live on the Droplet, separate from source control. Visitors may need to refresh to see changes; realtime updates are not currently required.
Original request: credentials in creds.json. Security interpretation adopted: a private server-side provisioning input only, never served publicly or committed. Persist password hashes rather than plaintext passwords. Owners/friends can be provisioned without editing frontend code.
No Supabase, GitHub Pages or external storage dependency in the final runtime. Keep the previous deployment available until the replacement is accepted.

## Working assumptions and open decisions
- One active draft at a time, one owner, date-only edition identifiers, per-photo comment toggle and per-friend/per-photo upload quota mirror the reviewed prototype. Confirm with the owner if a change is requested.
- Existing Supabase and browser-local data have not been inventoried. Migrate only actual data the owner wants to preserve. The owner registered parsa-rahbari.com and the Droplet DNS check is complete. Decide on the backup destination, friend account password reset and public comment moderation before final cutover.
- Final edition photography and approval of the implemented theme remain open.
