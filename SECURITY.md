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

- **Authentication is opt-in and off by default.** Setting `API_KEY`
  requires clients to send it as the `X-API-Key` header on every job-related
  route; leaving it unset (the default) keeps the API open, matching this
  project's zero-config demo scope. Set `API_KEY` before exposing this
  publicly with real data belonging to more than one person. The default is
  convenience for local trial, not a production posture.
- It's a single shared key, not per-user accounts: anyone holding the key
  can see every job. That's sufficient for a single operator or small trusted
  team, not for multi-tenant isolation.
- Uploads are capped by `MAX_UPLOAD_SIZE_MB` (default 25MB) but there is no
  rate limiting on any endpoint.

These are documented, intentional gaps for the project's current scope
(see [Deployment](https://s7g4.github.io/ledger-sentinel/deployment.html) in the docs), not
oversights to be silently patched around. Automated dependency scanning
(Dependabot, plus a `pip-audit` check in CI) catches known-vulnerable
dependencies as they're disclosed upstream.
