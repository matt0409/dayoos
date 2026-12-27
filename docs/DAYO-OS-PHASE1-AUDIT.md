# DAYO OS — Phase 1 Technical Audit Report

**Date:** 2026-12-27  
**Branch audited:** `arena/3488905e-dayoos` @ `890ecbb`  
**Mode:** Read-only audit. No application code was modified. This report is documentation only.  
**Secrets:** No real secrets are included in this report.

> **Scope note:** Two different Dayo OS artifacts were found.
>
> 1. The GitHub repository `matt0409/dayoos` contains a Linux live-ISO build system only.
> 2. The browser-based Dayo OS Web Edition was supplied separately as `Dayo-OS-Source-Full.zip` and audited read-only from a scratch extraction.
>
> The ISO builder and the web application are related by name/vision but are not currently integrated.

---

## A. Executive Summary

Dayo OS currently exists as two separate artifacts:

1. **Dayo OS Web Edition** — a zero-dependency, single-file browser desktop environment backed by a zero-dependency Node.js server. It includes a real window manager, 21 built-in apps, encrypted per-account storage, account/session management, TOTP two-factor authentication, a permission broker, encrypted backups, Ed25519-signed updates with rollback, a system monitor, and diagnostics.

   The server is the strongest part of the web edition. The client is functional but limited by a single concatenated global script, monkey-patching between layers, and several confirmed defects.

2. **Dayo OS ISO builder** — a debootstrap-based Debian 13 live-ISO build system modeled on wildos. The scripts are coherent, but no ISO has been produced or verified yet.

### Overall verdict

- The web edition is a credible foundation and can be modernized in place.
- Phase 2 does **not** require replacing the framework.
- The ISO builder needs one successful end-to-end build before its output claims can be trusted.
- Fix the high-priority client issues before building new features on top of the current rendering patterns.

### Findings tally

- **Critical:** 0
- **High:** 2
- **Medium:** 4
- **Low:** 4
- **Informational:** 1
- Additional potential risks are listed separately and are not presented as confirmed vulnerabilities.

---

## B. Project Structure

### B.1 GitHub repository

Repository inspected: `matt0409/dayoos`  
Branch: `arena/3488905e-dayoos`  
Commit: `890ecbb`  
Tracked files: 31  
Working-tree size: approximately 108 KB

The repository contains only an ISO build system:

| Area | Contents |
|---|---|
| Host entry point | `build-iso.sh` |
| Builder image | `build/Dockerfile` |
| ISO pipeline | `build/build.sh` |
| Package selection | `build/packages.list` |
| Boot/ISO assembly | `build/iso/grub.cfg`, `build/iso/make-iso.sh` |
| Chroot hooks | `build/hooks/10-locale.sh`, `90-cleanup.sh`, `95-manifest.sh` |
| Debian meta-packages | `packages/dayoos-base`, `packages/dayoos-desktop`, `packages/dayoos-live` |
| Documentation | `README.md`, `docs/INSTALL.md`, `docs/BUILD.md`, `SECURITY.md` |
| Verification | `tools/verify-iso.sh` |
| CI | `.github/workflows/build-iso.yml` |

Important absences in the GitHub repository:

- No browser frontend
- No Node backend
- No database code
- No `package.json` or lockfiles
- No Calamares configuration
- No branding assets, despite placeholder references
- No frontend/backend tests
- No built ISO artifact

### B.2 Web edition source

Supplied archive:

- `Dayo-OS-Source-Full.zip`
- Size: 1,968,629 bytes
- SHA-256: `4c2eb7f17bde97cc8ed210f761245b2583f0e26d45422cfe3c106b11ca5b75a2`

The archive contains 40 files in three top-level groups.

#### `dayo-os/`

| Path | Role |
|---|---|
| `index.html` | Shipped single-file client, 444,845 bytes / 6,983 lines |
| `server/server.js` | Zero-dependency Node HTTP server, 1,349 lines |
| `server/lib/crypto.js` | scrypt, AES-256-GCM, HKDF, TOTP, password policy |
| `server/lib/store.js` | Atomic JSON storage |
| `server/lib/net.js` | SSRF-guarded outbound fetch |
| `server/lib/backup.js` | Passphrase backup archives |
| `server/lib/update.js` | Signed-update verification and migrations |
| `server/tools/sign-update.js` | Update signing-key generation/signing CLI |
| `server/test/*.test.js` | 125 server tests |
| `tests/e2e/reliability.py` | Playwright/Chromium reliability suite |
| `docs/*.md` | Backup, update, reliability, and security-status documentation |

#### `dayo-os-build/`

Fragment sources used to build `index.html`:

1. `01-head.html`
2. `00-errors.js`
3. `00-auth.js`
4. `02-core.js`
5. `03-apps1.js`
6. `04-apps2.js`
7. `05-apps3.js`
8. `07-platform.js`
9. `08-design2026.js`
10. `09-looks.js`
11. `10-os2026.js`
12. `11-experience.js`
13. `12-security.js`
14. `13-backup.js`
15. `14-monitor.js`
16. `15-update.js`
17. `16-diagnostics.js`
18. `06-init.js` — intentionally loaded last despite its number

The concatenation was independently reproduced and was byte-identical to the shipped `index.html`:

- SHA-256: `e8b589a4497652e1bc81ffff5f13f021975324f87cccfc75bfacf5771a169b91`

Known build issue: `build.sh` writes to an absolute path from the original author's machine, `/home/user/dayo-os/index.html`, so it is not portable without adjustment.

#### `uploads/`

Contains one unreferenced 1,877,700-byte PNG logo, 1254×1254.

#### Runtime state correctly absent

Verified absent from the supplied archive:

- `server/data/`
- `master.key`
- `db.json`
- `.env*`

---

## C. Architecture Overview

### C.1 Client architecture

The web client is one inline HTML page containing one inline stylesheet and one inline script. There are no ES modules, imports, external fonts, CDN assets, or runtime network dependencies in the shipped page.

Load order is architecturally significant:

- `00-errors.js` installs the global error boundary and `DAYO_LOG`.
- `00-auth.js` provides `DAYO.api`, session handling, in-memory store synchronization, guest mode, and safe image processing.
- `02-core.js` provides utilities, icons, the virtual filesystem, settings, notifications, app registry, window manager, taskbar, Start menu, desktop icons, boot, lock, and power flows.
- `03-apps1.js` through `05-apps3.js` register the primary built-in applications.
- `07-platform.js` implements package detection, IndexedDB storage, App Center web entries, and runtime-manager concepts.
- `08-design2026.js`, `09-looks.js`, `10-os2026.js`, and `11-experience.js` layer the dock, menu bar, visual looks, virtual desktops, Launchpad, widgets, grouped notifications, icon pictures, and a second Mission Control implementation.
- `12-security.js` provides sign-in/unlock UI, idle timeout, permission broker, and Security Center.
- `13-backup.js`, `14-monitor.js`, `15-update.js`, and `16-diagnostics.js` provide backup, monitoring, updates, and diagnostics.
- `06-init.js` initializes settings, tray, clock, desktop icons, taskbar, and boot sequence.

Structural characteristics:

- Everything shares one global script scope.
- Later fragments extend earlier behavior partly by wrapping or replacing functions.
- Concatenation order is therefore semantic, not cosmetic.
- Mission Control exists in two implementations; the later one replaces the earlier at runtime.
- Dock magnification has two independent pointer-move listeners.
- Settings are a central mutable object persisted mostly as `dayo_settings`.

### C.2 Server architecture

The server is a single-process, zero-dependency Node.js HTTP server.

Important characteristics:

- One main request dispatcher in `server/server.js`.
- JSON state stored in `db.json`.
- Atomic tmp-file-plus-rename writes.
- Data directory created with restrictive permissions.
- Sensitive files use owner-only permissions.
- Master key is supplied by environment or generated into the server data directory.
- HKDF-derived purpose keys separate data encryption, HMAC/CSRF, and TOTP-secret protection.
- Per-account values are encrypted with AES-256-GCM and bound to user/key associated data.
- Session tokens are random, stored hashed, and transported in HttpOnly, SameSite=Strict cookies.
- Mutations require same-origin checks and an HMAC-based CSRF token.
- Passwords use scrypt with OWASP-recommended interactive parameters.
- Login has account lockout and IP throttling.
- TOTP secrets are encrypted at rest.
- Backups are encrypted server-side and can also be exported as passphrase-protected archives.
- Updates are Ed25519-signed and fail closed when no public key/source is configured.

### C.3 Client/server contract

The audit cross-checked client API calls against server routes. All client API paths map to real server endpoints, including parameterized data, backup, and permission paths.

One server endpoint appears unused by the shipped client:

- `POST /api/auth/logout-all`

Account export is used through the client's download helper.

---

## D. Feature Audit

Rating meanings:

- **Fully implemented:** real end-to-end behavior.
- **Partially implemented:** real but limited.
- **UI only:** interface exists without the underlying real-world function.
- **Broken:** present but defective.
- **Not implemented:** absent.

### D.1 Desktop shell

| Feature | Rating | Notes |
|---|---|---|
| Boot sequence | Partially | Animated boot is cosmetic, but post-boot routing is real |
| Login/register/unlock | Fully implemented | Server-backed, first-account owner flow, TOTP step-up |
| Guest mode | Fully implemented | Local-only data; honestly labelled |
| Lock screen/idle sign-out | Fully implemented | Client watchdog plus server idle expiry |
| Desktop icons | Fully implemented | Drag positions and custom icon pictures persist |
| Start menu | Fully implemented | Search, pinned apps, all apps, power actions |
| Taskbar | Fully implemented | Position/size settings and running indicators |
| System tray/clock | Fully implemented | Live clock and toggle states |
| Quick Settings | Partially | Brightness and volume are real client effects; Wi-Fi/Bluetooth are simulations; battery is hardcoded |
| Notifications | Partially | Toasts and grouped panel exist; notifications are not persisted; suppression bug confirmed |
| Context menus | Fully implemented | Used by desktop, files, and icons |
| Power actions | UI only | Appropriate simulation for a browser OS; restart is in-page |
| Global search | Partially | Start-menu app search only; no filesystem-wide content search |

### D.2 Window management

| Feature | Rating | Notes |
|---|---|---|
| Open/focus/close/minimize/maximize | Fully implemented | Central window manager |
| Drag and resize | Fully implemented | Pointer capture and eight resize handles |
| Snap | Fully implemented | Edge snapping and keyboard snapping |
| Fullscreen | Fully implemented | Added by later OS layer |
| Virtual desktops | Fully implemented | Persisted desktop assignments |
| Single-instance focus | Fully implemented | Existing window is focused instead of duplicated |
| Crash isolation | Fully implemented | Render errors show recovery panel and log the error |
| Mission Control | Partially | Live implementation clones window DOM; canvas/video-heavy windows may be stale or expensive |
| Window animation | Fully implemented | Motion setting can reduce/full/system-control animation |

### D.3 Navigation and looks

| Feature | Rating | Notes |
|---|---|---|
| Floating dock | Fully implemented | Zoom/magnification, running indicators, auto-hide, reorder |
| macOS menu bar | Fully implemented | Re-renders periodically while active |
| macOS/WildOS look switch | Fully implemented | CSS-driven and persisted |
| Launchpad | Fully implemented | Grid, folders, and search |
| Widgets | Partially | Fixed widget set; no widget gallery/customization |
| Keyboard shortcuts | Partially | Several shell shortcuts exist; no comprehensive shortcut reference found |

### D.4 Settings

| Feature | Rating | Notes |
|---|---|---|
| Personalization | Fully implemented | Theme, accent, wallpaper, look, dock, taskbar, motion |
| Custom wallpaper | Fully implemented | Device-local upload with size/type safeguards |
| Settings search | Fully implemented | Static index routed into settings pages |
| System page | Partially | Storage usage is real, but total capacity and device/user labels are fictional/hardcoded |
| Apps page | Fully implemented | Lists registered applications |
| Backup page | Fully implemented | Real server-backed backup/restore flow |
| Updates page | Fully implemented | Real signed-update workflow, fail-closed when unconfigured |

### D.5 Applications

| App | Rating | Notes |
|---|---|---|
| Files | Fully implemented | Virtual FS, folders/files, search, recycle bin, rename, history navigation |
| Write | Partially — security defect | Editor works, but saved HTML is reloaded unsanitized |
| Tables | Fully implemented with note | CSV and basic formulas work; formula evaluation should be replaced with a parser |
| Slides | Fully implemented | Editing and presentation mode work |
| Notes | Fully implemented | CRUD, search, autosave |
| Music | Partially | Real WebAudio playback of built-in synth tracks; no user audio library |
| Photos | Partially | Viewer/grid work; non-SVG source interpolation needs stronger validation |
| Terminal | Partially | Honest simulated shell over virtual FS |
| Calculator | Fully implemented | Keyboard and pointer input supported |
| Paint | Fully implemented | Canvas drawing and PNG export to virtual Pictures |
| Browser | Partially by design | Internal pages only; external URLs open in a new browser tab |
| Mail | UI only | Local demo mailbox; no mail transport |
| Calendar | Fully implemented | Month view and persisted events |
| Clock | Fully implemented | Clock, stopwatch, and timer |
| Store | UI only | Stub with placeholder items |
| App Center | Partially | Web entries are real; native package handling is detection/library only |
| Runtime Manager | Partially — broken probe | Cross-origin health probe is blocked by the page CSP |
| Security Center | Fully implemented | Account, sessions, permissions, activity, privacy, export, deletion |
| System Monitor | Fully implemented | Live-ish metrics and crash instrumentation while open |
| Diagnostics | Fully implemented | Client and server checks |
| Settings | Fully implemented | See §D.4 |

### D.6 Platform/package layer

Implemented:

- IndexedDB database for package metadata/blobs and installed records
- Magic-byte package detection for common formats
- 500 MB package-size guard
- Web-app registration and launch through the internal Browser app
- Pinning and desktop shortcuts
- Honest messaging that native packages are not executed in the browser

Limitations:

- Native executables are never run.
- Runtime health probing is blocked cross-origin by CSP.
- Runtime connections are reset to disconnected on reload.
- Flatpak detection is extension-only.

Rating: **Partially implemented**.

### D.7 Server-backed systems

| System | Rating | Notes |
|---|---|---|
| Accounts/sessions | Fully implemented | Registration rules, login, lockout, session revocation, expiry |
| TOTP 2FA | Fully implemented | RFC 6238-style flow with anti-replay protection |
| Encrypted data sync | Fully implemented | Debounced sync, retry/backoff, `pagehide` flush |
| Permission broker | Partially | Infrastructure exists; built-in adoption is incomplete |
| Network proxy | Fully implemented | Permission-gated and SSRF-protected |
| Backup/restore | Fully implemented | Scheduled/manual backups, preview, verify, restore, undo |
| Account export/deletion | Fully implemented | Export excludes passwords/secrets; deletion requires reauthentication |
| Signed updates | Fully implemented | Ed25519 verification, downgrade rejection, atomic install, rollback |
| Diagnostics API | Fully implemented | Server and client error reporting |

### D.8 ISO builder

| Feature | Rating | Notes |
|---|---|---|
| ISO build pipeline | Partially — never proven | Scripts are coherent, but no ISO has been built/verified |
| Boot menu | UI only | `dayoos.mode=` parameters are not consumed by any hook or init logic |
| Installer | Not implemented as configured | Calamares is packaged but no configuration/branding is shipped |
| Installed-user creation | Not implemented | No first-user/install customization flow |
| Live user safety | Broken/incomplete | Passwordless-sudo live user is never removed |
| Branding | Not implemented | Placeholder README only |
| Signed boot | Partially | Signed EFI binaries are extracted from Debian packages; unverified in a completed build |
| Publishing | Partially | Workflow exists, but GitHub Actions is disabled for the account |

---

## E. Code Quality Assessment

### Strengths

- Consistent use of escaping for most user-controlled text.
- App render errors are caught and logged.
- Server code is split into small focused libraries.
- Stable server error codes and audit events.
- Fail-closed defaults for registration, permissions, outbound proxying, and updates.
- Documentation generally matches implementation.
- No third-party dependencies in the web edition.
- Shipped client build is reproducible from fragments.
- Client has essentially no stray console logging.

### Weaknesses

1. **One global script scope.** The client has no module isolation, making collisions and hidden coupling likely.
2. **Monkey-patching is an architectural mechanism.** Later layers wrap or replace core functions; concatenation order therefore matters deeply.
3. **Duplicated shell behavior.** Mission Control and dock magnification were implemented more than once.
4. **Heavy `innerHTML` rendering.** The audit counted 128 `innerHTML` uses and only four `insertAdjacentHTML` uses. Most sampled sinks escape user data, but the pattern remains risky.
5. **Many inline handlers.** The audit counted 168 `.onclick` assignments and relatively few explicit listener removals.
6. **Deprecated APIs.** Write uses `document.execCommand`; Tables uses guarded `Function()` formula evaluation.
7. **Build portability.** The fragment build writes to an absolute original-host path.
8. **Incomplete cleanup discipline.** Some apps clean timers/listeners well; the pattern is manual and easy to miss.
9. **Stringly typed contracts.** Settings keys, app IDs, and permission names are repeated as literals across fragments.

Overall: **competent and readable, with a structural ceiling imposed by the single-file/global/monkey-patch model**.

---

## F. Security Assessment

Severity definitions:

- **Critical:** immediate severe compromise.
- **High:** serious exploitable/security-relevant defect.
- **Medium:** meaningful risk or broken security-adjacent feature.
- **Low:** limited impact or defense-in-depth issue.
- **Informational:** hardening/cleanup item.

“Confirmed” means directly evidenced in code or runtime smoke testing. “Potential” means plausible but not demonstrated.

### F.1 Confirmed findings

| ID | Severity | Finding |
|---|---|---|
| F-01 | **High** | **Stored XSS in Write.** Documents are saved as raw HTML and reloaded through `innerHTML` without sanitization. A crafted document can execute script in the OS origin. In the current single-user model this is primarily self-XSS, but it becomes cross-account/user-controlled when files are shared, imported, or restored from untrusted archives. |
| F-02 | **High** | **ISO live user retains passwordless sudo.** `liveuser` receives `NOPASSWD:ALL`; no mechanism removes or disables it for an installed system. This must be fixed before any public installed ISO. |
| F-03 | Medium | **Notification suppression bug.** `SYSTEM_APP_IDS` is a load-time snapshot. Apps registered later, including Monitor, Diagnostics, and packages added after login, can have notifications incorrectly suppressed. |
| F-04 | Low | **Fake battery UI.** Quick Settings hardcodes “Battery 100%”. The menu-bar tooltip admits simulation, but the panel itself presents it as real. |
| F-05 | Medium | **Runtime-manager health probe is CSP-blocked.** The client fetches a configurable runtime origin, but the served page CSP uses `connect-src 'self'`, so cross-origin runtime discovery fails in-browser. |
| F-06 | Low | **Permission broker bypass.** Clipboard writes in Update and Diagnostics directly call browser APIs instead of using the broker. Impact is policy inconsistency; clipboard read remains restricted by Permissions-Policy. |
| F-07 | Medium | **Guest data is plaintext localStorage.** This is disclosed in UI copy, but anyone or malware with browser-profile access can read guest notes/files/mail. |
| F-08 | Low | **Photos source interpolation is insufficiently validated.** Non-SVG image content is interpolated into `img src`. Current provenance is app-generated, but imported content needs validation. |
| F-09 | Low | **Settings reset is incomplete.** The reset action deletes a hardcoded subset of keys, so some data such as installed-app/pinned state can survive an action presented as clearing all data. |
| F-10 | Informational | **Tables uses guarded `Function()`.** A strict allowlist precedes evaluation, so it was not confirmed exploitable. Replace with a real parser to remove code-generation risk. |

### F.2 Potential risks

| ID | Severity | Risk |
|---|---|---|
| P-01 | Medium | Incomplete sink-by-sink `innerHTML` XSS review. F-01 proves the class is present; other sinks sampled mostly used escaping correctly. |
| P-02 | Medium | Session cookie `Secure` flag defaults off. Correct for loopback HTTP development, dangerous if deployed over plain HTTP with defaults. Production guidance must require HTTPS and `DAYO_COOKIE_SECURE=true`. |
| P-03 | Low | Whole-JSON-database rewrite on every save and a single-process assumption. Two server processes sharing one data directory could lose updates. |
| P-04 | Low | Login throttling is primarily per-IP and can behave poorly behind shared NAT; account lockout mitigates credential attacks. |
| P-05 | Low | Update signing-key custody is undocumented; the key is the root of trust for the whole web client. |
| P-06 | Informational | ISO builder uses privileged container operations and HTTP Debian bootstrap; output is checksum-verified but not release-signed. Acceptable for a hobby pipeline, not yet production-release grade. |

### F.3 Verified security strengths

- scrypt password hashing with per-password salts.
- Timing-equalized unknown-user login behavior.
- Password length/common-password/username-inclusion policy.
- AES-256-GCM at-rest encryption.
- Per-user/per-key associated-data binding.
- HKDF-derived purpose keys.
- HttpOnly, SameSite=Strict session cookies.
- Hashed session tokens at rest.
- Idle and absolute session expiry.
- Session limits and revocation.
- Exact-origin checks plus timing-safe HMAC CSRF tokens on mutations.
- JSON content-type enforcement for state-changing requests.
- Account lockout and IP throttling.
- TOTP anti-replay protections.
- Permission-gated outbound proxy.
- Strong SSRF defenses: blocked address classes, DNS-answer validation, IP pinning, redirect revalidation, HTTPS-only behavior, response limits.
- Strict page CSP with per-request nonce.
- No external scripts, fonts, trackers, or CDN dependencies in the shipped page.
- No `eval`, `document.write`, WebSocket, or XHR in the client.
- External `window.open` calls use `noopener`.
- Sensitive operations require reauthentication and typed confirmations.
- Signed updates fail closed without a configured signing key/source.
- Backups use integrity checks and restore safety snapshots.
- No credential patterns were found by the audit secrets scan, although scan output values were redacted and no actual secrets should ever be committed.

### F.4 Storage/security summary

- Signed-in user app data is stored encrypted on the server.
- Browser local storage for signed-in users primarily holds a remembered username, not plaintext app data.
- Guest data remains plaintext in browser local storage.
- Package blobs are stored locally in IndexedDB but are not executed by the browser OS.

---

## G. Architecture Assessment for Future Features

### G.1 Structural constraints

Three properties will affect most future work:

1. One global client script scope.
2. Monkey-patch layering and order-dependent behavior.
3. String-template/`innerHTML` rendering without a central sanitization component.

### G.2 Feature readiness

| Future feature | Readiness | Assessment |
|---|---|---|
| Security Center expansion | Good | APIs and event taxonomy exist; broker adoption and F-03 need completion |
| Modern authentication/passkeys | Moderate | Current session/TOTP model can be extended; WebAuthn would require new server flows |
| Granular permissions | Good foundation | Data model exists; enforcement must be routed through capability helpers |
| Backup expansion | Good | Core backup/restore model is already strong |
| Theme Studio | Moderate | CSS variables support tokens, but a frozen token contract is needed first |
| Dayo Store | Poor today | Store is a stub; App Center plus signed-update infrastructure could become the foundation |
| Extensions | Poor today | No sandbox, capability isolation, or extension API; unsafe to promise yet |
| Cloud sync | Moderate | Current account KV sync is a start; conflict handling and scalable storage are missing |
| System Monitor expansion | Good | Instrumentation hooks exist |
| Update Center expansion | Good | Signed pipeline exists; key custody and channels need design |
| Developer tools | Partial | Diagnostics/monitor/error log exist; inspector tooling is absent |
| Diagnostics expansion | Good | Server/client reporting foundations exist |
| Accessibility | Weak | Architecture and component patterns need a dedicated pass |

### G.3 Recommended structural upgrades

Before major features:

1. Introduce module boundaries or scoped fragments with explicit registration APIs while preserving the single-file deployment option.
2. Introduce a central escaping/sanitization/rendering discipline; sanitize Write content on load.
3. Route clipboard, notifications, media, geolocation, network, and file capabilities through broker-checked helpers attributed to an app ID.
4. Replace guarded `Function()` formula evaluation with a parser.
5. Document and eventually replace the single-process JSON-store assumption.

---

## H. Performance and UX Assessment

### H.1 Performance observations

Measured shipped-page properties:

- Raw HTML size: 444,845 bytes
- Approximate gzip size: 112,463 bytes
- One inline script: about 412,136 bytes of JavaScript
- Zero external subresources

Other observations:

- Parse cost dominates initial load; no code splitting is possible in the current shape.
- No service worker, so cold offline startup is unavailable.
- Menu-bar rendering occurs periodically while the macOS look is active.
- Notes and Slides re-render lists during editing.
- Mission Control clones live window DOM, which can be costly for canvas/video-heavy windows.
- Server boot embeds decrypted user data in the page; very large accounts would create very large HTML responses.
- Whole-database JSON rewrites limit server scaling.

### H.2 UX strengths

- Both macOS-like and WildOS-like shell modes are genuinely implemented.
- Settings persist for signed-in users.
- Common app grammar across toolbar/status-bar/dialog patterns.
- Crash recovery is user-friendly.
- Offline sync retry behavior is surfaced.
- Guest mode limitations are labelled.
- Package installation copy clearly states native packages are not executed.
- Existing e2e checks include basic accessible-name assertions.

### H.3 UX weaknesses

- Battery is fake.
- Storage capacity and device/user labels are fictional.
- Mail and Store appear in the launcher without clear stub labelling.
- Notifications are not persisted across reloads.
- No print support was found.
- No filesystem-wide content search.
- No comprehensive shortcuts/help reference was found.
- Settings reset does not fully match its promise.
- Terminal and Music are honest simulations but limited demo-grade features.

### H.4 Accessibility

Positive elements:

- Page declares language/title.
- Several controls have accessible names/labels.
- Existing e2e checks button names and input labels.
- Light/dark themes and reduced/full motion settings exist.

Gaps:

- Many interactions are click handlers on generic elements.
- Focus trapping and focus return in modals were not established.
- Keyboard-only task completion was not fully audited.
- `prefers-reduced-motion` was not found to be respected automatically.
- Canvas-only Paint has no equivalent non-visual workflow.
- Small targets and dense custom widgets need review.

Overall accessibility status: **not WCAG-conformant based on this static audit**.

---

## I. Testing Assessment

### I.1 Server tests — executed

Command conceptually run against the extracted scratch copy:

```bash
node --test test/*.test.js
```

Result:

- **125 tests passed**
- **0 failed**
- **23 suites**
- Runtime: approximately 6.9 seconds

Coverage includes:

- Crypto helpers and RFC TOTP vectors
- Password policy
- SSRF address classes
- CSP/security headers
- Source-file non-serving
- Master-key file permissions
- Account creation/login/lockout
- CSRF, Origin, and content-type rejection
- Per-account data encryption and isolation
- Session revocation and IDOR checks
- TOTP lifecycle and reuse rejection
- Password-change session revocation
- Permission defaults/transitions
- Proxy gating and denied-attempt logging
- Export and account deletion
- IP/login throttling
- Idle/absolute session expiry
- Backup payloads and passphrase archives
- Backup create/preview/verify/restore/undo/delete
- Damaged/missing backup recovery
- Scheduled backups
- Update signature verification
- Compatibility/migrations
- Diagnostics API and error ingestion

### I.2 Client syntax/build verification — executed

Verified:

- Server JavaScript files pass `node --check`.
- Extracted shipped client JavaScript passes `node --check`.
- Fragment concatenation reproduces shipped `index.html` byte-for-byte.
- Live scratch server booted, served the page with nonce CSP, rejected unauthenticated protected API access, and completed a synthetic first-user registration in a throwaway data directory.

### I.3 Browser e2e suite — inspected, not rerun

The supplied Playwright/Chromium suite contains checks for:

- Sign-in availability
- Opening applications without page errors
- Crash panel and recovery
- Server-error messaging
- Offline edit persistence
- Window operations
- Heap growth over repeated app cycles
- Diagnostics consistency
- Basic accessible names/labels
- Page-size limit

It was **not rerun in this audit environment** because no browser or Playwright installation was available. Project documentation reports prior Chromium results, but this audit does not independently claim them.

Known coverage gaps:

- Firefox/WebKit
- Service worker/cold offline startup
- Full keyboard/screen-reader accessibility flows
- Long soak testing
- Some Security Center browser flows

### I.4 ISO builder testing

- Shell scripts pass syntax checks.
- No ISO test suite exists.
- GitHub Actions is disabled for the account, so the workflow has not produced a verified built ISO in this environment.
- `bash -n` success is not a substitute for an end-to-end ISO build.

---

## J. UI/UX Resource Compatibility Review

No resources were installed or integrated during Phase 1. Compatibility was assessed against the current constraints: vanilla JavaScript, inline CSS, no external requests, and strict CSP.

| Resource category | Compatibility | Assessment |
|---|---|---|
| Lucide icons | Compatible | Inline SVG approach fits the existing hand-rolled icon dictionary |
| Bunny Fonts | Partially compatible | Self-hosting can fit; hotlinking would violate the zero-external-load model |
| Google Fonts | Partially compatible | Font files would need local hosting/subsetting |
| Radix UI | Not directly compatible | React-based; patterns can inspire accessible primitives |
| shadcn/ui | Not directly compatible | React/Tailwind ecosystem |
| HeroUI | Not directly compatible | React ecosystem |
| Material Tailwind | Not directly compatible | React/Tailwind ecosystem |
| Preline/Flowbite/HyperUI/Origin UI | Not directly compatible | Framework/component ecosystems rather than drop-in vanilla assets |
| DaisyUI theme generator | Reference only | Token/palette output would need translation |
| tweakcn/shadcn themes | Reference only | Useful for palette/token exploration |
| Realtime Colors/Coolors | Compatible as references | Palette values can feed CSS variables |
| Tailwind color documentation | Reference only | Palette reference; adopting Tailwind is not recommended for the current architecture |
| 21st.dev/Magic UI/Aceternity/React Bits/Motion Primitives | Reference only | React/motion ecosystems; useful for interaction/motion inspiration |
| Unsplash/Pexels | Partially compatible | Imagery would need local bundling and size/license review |
| SVGBackgrounds | Compatible | Static SVG/CSS backgrounds fit existing wallpaper techniques |
| Watermelon free components | Unverified | Framework requirements were not established in this pass |

Conclusion: most listed resources are React-ecosystem references. Directly adoptable pieces are limited mainly to icons, palettes, self-hosted fonts, and static SVG backgrounds.

---

## K. Prioritized Roadmap

Estimates are single-developer planning ranges, not commitments.

Legend: **S** ≤2 days · **M** 3–7 days · **L** 1–3 weeks · **XL** >3 weeks

### P0 — Correctness and trust fixes

| Item | Estimate |
|---|---|
| Sanitize Write documents on load and audit remaining HTML sinks | M |
| Fix notification system-app snapshot | S |
| Replace fake battery/storage/device identity with real data or explicit simulation labels | S |
| Decide CSP/runtime-origin policy for Runtime Manager | S–M |
| Make Settings reset match its promise | S |

### P1 — Architecture hardening

| Item | Estimate |
|---|---|
| Introduce module/scoped-fragment boundaries while preserving single-file output if desired | L–XL |
| Route sensitive capabilities through broker-checked helpers | M |
| Replace Tables `Function()` with a parser | M |
| Replace deprecated `execCommand` editor operations | M |
| Plan scalable server storage and document single-process constraints | L |
| Publish secure deployment guidance for HTTPS/proxy/cookie settings | S |

### P2 — ISO builder track

| Item | Estimate |
|---|---|
| Re-enable GitHub Actions and complete first verified amd64 ISO | M |
| Add Calamares configuration and branding | M–L |
| Implement `dayoos.mode=` behavior, installed-user creation, and liveuser removal | M |
| Add ISO signing/verification and CI artifact checks | M |

### P3 — Later features

| Item | Estimate |
|---|---|
| Theme Studio after freezing the token contract | L |
| Dayo Store using signed manifests | L–XL |
| WebAuthn/passkeys | M–L |
| Cloud sync protocol and conflict UX | XL |
| Extension sandbox/API | XL |

---

## L. Technical Debt Register

| ID | Debt | Impact |
|---|---|---|
| L-1 | Global single-scope client script | Collisions and hidden coupling |
| L-2 | Monkey-patch layering | Order-dependent behavior and difficult testing |
| L-3 | Duplicate Mission Control/dock logic | Divergent fixes and duplicated event work |
| L-4 | `innerHTML` rendering without central sanitizer | XSS-class risk |
| L-5 | Deprecated `execCommand` and guarded `Function()` | Future browser/audit risk |
| L-6 | Whole-database JSON store and full-data boot payload | Scaling ceiling |
| L-7 | In-memory notifications | Data loss on reload |
| L-8 | Simulated values presented as real | User-trust and support issues |
| L-9 | Non-portable build path and misleading fragment numbering | Reproducibility friction |
| L-10 | Unproven ISO pipeline and unconfigured installer | ISO track cannot yet be trusted |
| L-11 | No client unit-test layer; Chromium-only e2e | Regression risk in client shell |
| L-12 | Incomplete accessibility model | WCAG and audience gaps |

---

## M. Risk Assessment

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Stored XSS from imported/restored Write documents | Medium, rising with sharing/import features | High | Sanitize on load; treat imported files as untrusted |
| Public ISO retaining passwordless-sudo live user | High if shipped before fix | High | Remove/convert live user during install before public release |
| Plain-HTTP production deployment with insecure cookie default | Medium | Medium–High | HTTPS deployment guide and secure defaults for non-loopback hosts |
| Phase 2 refactor breaks order-dependent shell behavior | High | Medium | Characterization e2e and strangler-style replacement |
| Update signing-key loss or compromise | Low | High | Documented offline custody and backup procedure |
| GitHub Actions remains disabled and ISO track rots | Medium | Medium | Account owner enables Actions and validates workflow |
| Security Center browser flows fail in real browsers | Medium | Medium | Add targeted browser e2e coverage before relying on them |

---

## N. Phase 2 Recommendation — Design System & Desktop UI/UX Modernization

Phase 2 should modernize the interface and component system **without replacing the existing framework**.

Recommended sequence:

1. **Land P0 correctness fixes first or as entry work.**
   - Write sanitization
   - Notification snapshot fix
   - Honest battery/storage/identity states
   - Runtime/CSP decision
   - Complete reset behavior

2. **Freeze a design-token contract.**
   - Color roles
   - Accent behavior
   - Spacing and radius scales
   - Typography
   - Motion duration/easing
   - Focus and disabled states

3. **Build reusable vanilla primitives.**
   - Buttons, menus, dialogs, sliders, toggles, fields, notifications
   - Focus trap and focus return for modals
   - Keyboard and screen-reader semantics
   - Lucide-style inline SVG icon consistency

4. **Modernize shell surfaces.**
   - Single Mission Control implementation
   - Single dock magnification behavior
   - Clear labelling for simulated/stub apps
   - Persisted notifications if product scope allows

5. **Accessibility pass.**
   - Visible focus
   - Keyboard completion paths
   - Reduced-motion media query support
   - Larger primary targets
   - Documented shortcuts

6. **Guardrails.**
   - Extend browser e2e before refactoring
   - Screenshot checks for both looks
   - No unrelated feature additions during Phase 2

Explicitly defer module-ization, cloud sync, extensions, Dayo Store, and ISO completion to separate phases/tracks.

---

## O. Final Verdict

The Dayo OS Web Edition is a real functioning system with a strong server-side foundation and a client that needs focused hardening rather than replacement. Its most important next steps are sanitization, capability-boundary completion, and architectural modularization.

The ISO builder is coherent scaffolding that has not yet been proven by a successful build. It should not be represented as a completed installable product until:

1. GitHub Actions or an equivalent builder produces an ISO.
2. Calamares is configured.
3. Branding assets exist.
4. `dayoos.mode=` behavior is implemented.
5. The passwordless-sudo live user is removed or converted safely during installation.
6. The resulting ISO is boot-tested.

### Audit method

- Read the GitHub ISO-builder repository.
- Extracted and inventoried the supplied web-edition zip in scratch space.
- Reproduced the fragment concatenation and verified byte-identical output.
- Inspected server, libraries, tests, and client fragments.
- Cross-checked client API calls against server routes.
- Ran syntax checks.
- Ran the 125-test server suite successfully.
- Booted a scratch server and smoke-tested health, page delivery, unauthenticated rejection, and first-user registration using synthetic scratch-only data.
- Scanned supplied text for common secret patterns; findings were not printed.
- Did not install dependencies, modify application code, or run browser e2e tests due to sandbox limitations.

### Final recommendation

Approve **Phase 2 — Design System & Desktop UI/UX Modernization** only after the P0 fixes are scheduled as entry work. Keep the ISO builder as a parallel track gated on a first verified ISO build.
