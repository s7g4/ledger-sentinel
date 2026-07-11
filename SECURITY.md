# Security Policy

## Reporting a vulnerability

If you find a security issue in this project, please report it privately
rather than opening a public issue: email shauryagaur07@gmail.com with a
description and, if possible, steps to reproduce. Please allow a reasonable
window to respond and address the issue before any public disclosure.

## Supported versions

This project does not maintain multiple release branches. Only the `main`
branch receives fixes.

## Known scope limitations

This is a single-tenant demo/portfolio project, not a hardened multi-user
service. In particular:

- **No authentication or authorization.** Every endpoint is open. `GET /jobs`
  returns all jobs, and any client that knows or discovers a `job_id` can
  read that job's transactions via `GET /jobs/{id}/results`. Do not deploy
  this publicly with real financial data belonging to more than one person
  without adding an auth layer first.
- Uploads are capped by `MAX_UPLOAD_SIZE_MB` (default 25MB) but there is no
  rate limiting on any endpoint.

These are documented, intentional gaps for the project's current scope
(see [Deployment](https://s7g4.github.io/ledger-sentinel/deployment.html) in the docs), not
oversights to be silently patched around. Automated dependency scanning
(Dependabot) is enabled to catch known-vulnerable dependencies as they're
disclosed upstream.
