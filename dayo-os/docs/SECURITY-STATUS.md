# Dayo OS — Security status

This file lists what is implemented and tested, and what is not finished. It is not a scan result and not an audit.

## Implemented and covered by automated tests (`server/test/`, 85 tests)

- **Passwords:** scrypt hashes (N=16384, r=8, p=1, per-password salt). Passwords are never stored in browser storage.
- **Sessions:** random tokens, HttpOnly, SameSite=Strict cookies, idle timeout (4 h by default), 12 h maximum, logout and logout-all, revoke a single session.
- **Login protection:** lockout after 5 failed attempts for 15 minutes, per-IP limits, a global API rate limit, and the same response time for unknown and known usernames.
- **Two-factor authentication:** TOTP (RFC 6238 test vector checked), with replay protection on each time step.
- **CSRF and origin:** every state-changing request needs the CSRF token and an allowed origin.
- **Data isolation:** each account's data is encrypted separately (AES-256-GCM, bound to account and key name). Cross-account access returns 404.
- **Permissions:** server-side, per app and per resource (files, camera, microphone, notifications, clipboard, location, network). The network proxy blocks private and loopback addresses (SSRF guard).
- **Account export and deletion**, with password confirmation.
- **Backup and recovery:** see `docs/BACKUP.md`. Covered by 35 tests, including corruption, missing files, wrong passphrase, tampering, cross-account access, CSRF, scheduling, retention and cleanup of interrupted writes.
- **Browser (checked in a real browser, Chromium):** first-run sign-up, sign-in, wrong-password message, no password in localStorage or sessionStorage, guest mode, the Security Center overview, and the Backup & Recovery page (create, preview, restore, undo, download, import).

## Not finished

- **Security Center pages** other than Overview (Account, Sessions, Permissions, Activity, Privacy) have not been tested in a browser.
- **Permission prompts** (allow once, always, never) have not been tested in a browser.
- **`innerHTML` review:** the flagged sites have not all been reviewed for XSS. Server-provided text in the new backup page is escaped.
- **Route matching:** not every client call has been checked against the server routes in an automated way.
- **Dependency scanning:** the server has no third-party dependencies, so there is nothing to scan. The browser code uses no third-party libraries. No vulnerability database check has been run.
- **Clickjacking and headers:** the server sends `X-Frame-Options: DENY` and a CSP. They have not been checked against a headers scanner.
- **Malicious uploads:** images are re-encoded (metadata and scripts stripped) before storage. Other file types are not accepted for upload.
- **External penetration test:** not done.

## Limits that stay

- Browser JavaScript cannot provide antivirus, kernel protection, hardware-backed key storage, or isolation from the host.
- The server key (`master.key`) protects data at rest only if it is kept separate from the data directory. Anyone with both can read the data.
- The JSON file store is for development. Use a real database with access controls for production.
- Guest-mode data is not encrypted and sits in browser storage.
