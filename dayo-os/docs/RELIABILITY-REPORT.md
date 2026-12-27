# Dayo OS Reliability Audit and Fixes

Scope: the live build (`index.html`), the server (`server/server.js`), and the Diagnostics app.
Tests: 125 server tests (`node --test test/`), 25 end-to-end checks (`tests/e2e/reliability.py`).

## Method
1. Opened each of the 21 registered apps in a live browser and checked for page errors and empty content.
2. Measured heap growth over 32 open/close cycles after forced garbage collection.
3. Simulated a crashing app render, a connection loss while editing, and a server 500 response.
4. Checked window management (maximize, minimize, restore, close) and layouts at 800x600 and 390x844.
5. Ran automated accessibility checks for button names, input labels, document language and title.
6. Measured page size and time to the sign-in screen.

## Defects found and fixed (each confirmed in a browser before the fix)

| # | Area | Defect | Fix |
|---|------|--------|-----|
| 1 | Data persistence | A failed save was kept but never retried. The notice said "retrying on the next change", so an edit made while offline was lost on reload. Confirmed: the offline text was missing after reconnect and reload. | Retries with backoff (2 s up to 60 s), retries immediately when the browser comes back online, and warns before the tab closes with unsaved changes. "All changes are saved" appears only when nothing is pending. |
| 2 | Persistence | A failed save could overwrite a newer edit made while the save was in flight. | A newer edit now takes precedence over the failed older one. |
| 3 | Window management | Closing and reopening a single-window app within its 150 ms close animation returned the closing window. That window then disappeared. Confirmed in the browser. This also broke "Restart app". | The window lookup skips windows that are closing. |
| 4 | Crash recovery | A render that threw during open depended on the System Monitor's wrapper. Without it, a half-built window was left behind. | The window manager is now an error boundary. It shows a recovery panel with Restart and Close, the error is logged, and the registry stays consistent. |
| 5 | Error logging | Errors were not collected centrally. Unexpected server errors were only printed to the console. | `00-errors.js` collects page errors, unhandled promise rejections and render crashes. Signed-in accounts send their reports to the server, validated and rate limited, stored per account and removed when the account is deleted. Unexpected server errors are kept without user data. |

## Verified without defects
- All 21 registered apps open with content and no page errors.
- 32 open/close cycles after garbage collection stayed within 4 MB of the starting heap.
- No horizontal page overflow at 800x600 or 390x844. The Settings window fits both sizes.
- A server 500 gives a plain-language message. Signed-in use shows no raw data.
- Every visible button has an accessible name, and every visible input has a label (automated check).
- The app page is 444 KB. The sign-in screen appears in about 3 seconds on this test host.

## New: Dayo Diagnostics
Opened from Settings > Apps or Start search. It runs real checks:
- Browser connection, Dayo OS server response time, server resources (uptime, memory, load), saved data, backups, updates
- Browser storage read/write and quota, unsaved changes, window registry consistency, page memory
- Errors from this browser, the account, and the server, with messages and stacks
- A verdict that matches the checks. Checks that cannot run are labelled "Not available" with the reason. None are shown as passed.
- Copy report (no file contents, passwords or session data) and clear browser log / account reports

## Unresolved problems
- **Browsers:** only Chromium was tested. Firefox and WebKit are downloaded but cannot start on this host because system libraries are missing and there is no root access to install them.
- **Cold start offline:** a page reload with no connection cannot load the app. There is no offline shell or service worker. Connection loss during a session is handled.
- **Accessibility:** only automated name and label checks were run. There was no keyboard-only walkthrough, no screen reader test and no contrast check.
- **Loading performance:** single 444 KB bundle, not optimised. Not measured on slow networks.
- **Soak testing:** the heap test covers 32 cycles. There is no multi-hour run.
- **Two crash lists:** the System Monitor keeps its own crash list, separate from the central log.
- **Guest mode:** not covered by the end-to-end suite.
- **Report throttling:** each account may send 30 error reports per minute. Bursts beyond that are dropped and counted as a warning in Diagnostics.
- **Diagnostics visibility:** every signed-in account can see host load and memory. On a server shared by several accounts, that may need to be restricted to the owner.

## How to run
- Server tests: `cd server && node --test test/`
- End-to-end: `DAYO_URL=http://127.0.0.1:3000 DAYO_USER=owner DAYO_PASS='...' python3 tests/e2e/reliability.py` (needs `pip install playwright` and `playwright install chromium`)
