# Parsa's Gallery — instructions for coding agents

These instructions apply throughout the repository. They are the durable entry point for Codex and other development agents. The project must remain understandable without access to any prior ChatGPT conversation.

## Start every session
1. Read this file, REQUIREMENTS.md, ARCHITECTURE.md, ROADMAP.md and PROJECT_STATUS.md.
2. Inspect the current branch, Git status, actual source, tests and recent commits. Do not mistake a planned item for a completed implementation.
3. Summarize the next bounded task and any conflict with documented decisions. If an essential product choice is unresolved, ask; otherwise proceed with a conservative default and record it.
4. At the end of each meaningful task, update PROJECT_STATUS.md with verified results, test commands/outcomes, known issues and the next step. Update the other documents if a decision changes. Never log credentials or sensitive personal data.

## Project intent
Build and self-host Parsa's Gallery: a minimal, dark, Persian-inspired photography gallery with dated editions, a single owner, tagged friends and named visitors. Preserve the existing frontend and the user's validated workflows; do not redesign gratuitously. The canonical functional requirements are in REQUIREMENTS.md.

## Development constraints
- Work on self-hosted, not main. Do not force-push, rewrite history, merge into main or change GitHub Pages/Supabase without explicit instruction. The existing site remains a fallback until cutover is approved.
- Existing root HTML/CSS/JS is the reference frontend. Reuse it; keep vanilla JavaScript and CSS unless a future decision explicitly justifies a framework.
- Target a native Ubuntu 24.04 LTS deployment, Python/FastAPI, SQLite WAL, local filesystem storage, uv, Caddy and systemd. Avoid Docker, external managed databases and unnecessary services.
- Keep application code and persistent data separate. Never put database files, uploads, backups, real credentials or secrets in a Git checkout. This is a public repository.
- Use incremental commits, tests and migrations. Preserve uncommitted work. Do not delete or overwrite existing data to make a test pass.
- Implement against the backend's enforced authorization, not a frontend role selector. Never fall back silently to simulated owner or friend login in the self-hosted build.
- Keep public responses free of private friend emails, password hashes, session tokens and filesystem paths. Treat all uploads and user input as untrusted. Use parameterized database queries, escaped output, bounded uploads, CSRF protection, and explicit authorization on every mutation.
- For destructive actions, require an explicit UI confirmation and atomic logical updates. Clean media only after confirming it is no longer referenced. Never run destructive operations against live data as tests.
- Use an isolated temporary database and media directory for tests. Validate server-side permissions and publication invariants, not just interface behavior.
- Work as the non-root Linux user parsa. Avoid unrestricted sudo, disabling security controls, exposing the development server publicly, or accessing secrets unnecessarily. Installation, firewall changes, public deployment, migration of real data and retirement of the old service must follow the user's authorization and the roadmap.
- Do not claim a deployment, migration, integration or test succeeded unless actually verified. Report blockers directly.

## Persistence of project knowledge
REQUIREMENTS.md is product intent; ARCHITECTURE.md records design decisions and alternatives; ROADMAP.md records acceptance gates; PROJECT_STATUS.md is the living handoff. Keep them consistent with the implementation. Record any user-approved changes with date and reason, particularly category rules and permission boundaries. Do not store chat transcripts or private details in this public repo.

A new ChatGPT conversation can use the repository URL and self-hosted branch plus these files as its context. A new Codex session should start in the repository root. No model or conversation is the source of truth.
