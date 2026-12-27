# Dayo OS Web Edition

Dayo OS Web Edition is the browser-based Dayo OS: an original desktop environment running as a single self-contained web page, backed by a zero-dependency Node.js server for accounts, encrypted per-user storage, backups, diagnostics, and signed updates.

This folder is the shipped product. The editable sources live in `../dayo-os-build/` (see Phase 2 notes in `../docs/DAYO-OS-PHASE2-REPORT.md`).

## Status: FROZEN PROTOTYPE (owner-approved 2026-12-27)

Per `docs/DAYO-OS-ARCHITECTURE-PLAN.md`, the Web Edition is preserved as a
reference prototype for concepts (desktop, settings, security center,
backup, theming) whose production implementations are native Linux/KDE
components in the ISO. Do not add browser-only system features here; do not
delete this track without explicit owner approval.

## Run

Requirements: Node.js 18 or newer. No `npm install` is needed — the server uses only the Node standard library.

```bash
cd dayo-os/server
node server.js
```

Then open the printed local URL (default `http://127.0.0.1:3000`). The first account you create becomes the owner account. Guest mode is also available from the sign-in screen; guest data never leaves the browser.

Useful environment variables:

| Variable | Purpose |
|---|---|
| `PORT`, `HOST` | Listen address (defaults `3000`, all interfaces) |
| `DAYO_DATA_DIR` | Server data directory (default `server/data`) |
| `DAYO_MASTER_KEY` | Base64 32-byte master key; otherwise one is generated in the data directory |
| `DAYO_COOKIE_SECURE=true` | Send session cookies with `Secure` (use behind HTTPS) |
| `DAYO_ALLOW_REGISTRATION=true` | Allow more accounts after the first |
| `DAYO_UPDATE_URL`, `DAYO_UPDATE_PUBKEY` | Signed-update source; updates stay disabled until both are configured |

## Build the client

From the repository root:

```bash
sh dayo-os-build/build.sh
```

This concatenates the fragments in `dayo-os-build/` (in the load order prescribed by the script) into `dayo-os/index.html`.

## Test

Server tests (no dependencies required):

```bash
cd dayo-os/server
node --test test/*.test.js
```

Browser end-to-end checks live in `tests/e2e/reliability.py` and require Playwright with Chromium.

## Layout

- `index.html` — generated single-file client (do not edit by hand)
- `server/server.js` — HTTP server, API routes, CSP-nonce page serving
- `server/lib/` — crypto, store, SSRF-safe fetch, backups, updates
- `server/test/` — Node test suites
- `tests/e2e/` — Playwright reliability checks
- `docs/` — backup/update/security/reliability documentation

Runtime state (`server/data/`, including the generated master key and database) is created on first run and must never be committed.
