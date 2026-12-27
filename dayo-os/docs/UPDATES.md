# Dayo OS Update Center

## What is real and what is not
- **Installed version:** `server/version.json` (1.0.0, data format 1). After an install the server records the installed version in `updates/state.json`.
- **Update source:** none is configured by default. The Update Center says so, and "Check for updates" stays disabled. No update is shown unless one was verified.
- **Import:** a signed `.dayo-update` file can be imported from Settings > Updates.

## Setting up an update feed (server owner)
1. Generate a signing key pair, offline: `node server/tools/sign-update.js keygen <dir>`.
2. Keep `update-signing.key` private. Deploy `update-signing.pub` as `server/update-signing.pub` or set `DAYO_UPDATE_PUBKEY`.
3. Set `DAYO_UPDATE_URL` to an **https** address that serves the signed package. Private and local addresses are blocked.
4. Sign releases with `node server/tools/sign-update.js sign --key ... --bundle index.html --version X.Y.Z --released YYYY-MM-DD --notes notes.md --out X.Y.Z.dayo-update`. The tool verifies the result with the public key before writing it.

Without a public key, nothing is accepted. Without a source URL, only imports work.

## What a package can change
- Only `index.html` (the web app). Server code, `server.js`, the data directory and the keys are never changed from the UI. Any other file name is refused.
- Data changes come from a closed list: `set_default` (only if missing), `rename` (kept if the target exists), `remove` (named keys only). Nothing in a package is executed.

## Verification
- Ed25519 signature over the canonical JSON of the package, checked against the configured public key.
- SHA-256 and byte length of every file, checked against the signed content.
- Format, version, API level, data schema, compatibility range and migration syntax.
- Downgrades and reinstalls of the same version are refused.
- Stored packages are re-verified before install, so an edited file is refused.

## Install safety
1. Re-authentication (password, and 2FA code when enabled) and typing `UPDATE`.
2. The previous `index.html` is saved for rollback.
3. The new file is written atomically and read back to check its checksum.
4. A pre-update backup of the user's data is written (Backup & Recovery, kind "Before update").
5. Migrations are applied. If any step fails, the old file is restored and the error is recorded in history with the step name.

Data is never overwritten silently. Existing values are kept by `set_default` and `rename`.

## Rollback
- Rolls back the web app to the previous version (one level, and it can be reversed). Data is not changed by a rollback.
- To undo data changes, restore the "Before update" backup in Backup & Recovery.

## Data migration for other accounts
The web app is shared, but each account's data has its own format. Accounts on an older format see "Migrate my data" in Updates. It takes a backup first, then applies the listed changes.

## Notifications and history
- The server checks once a day when a source is configured.
- The browser notifies each account once per new version.
- History lists checks, installs, migrations and rollbacks, with step, error code and message. "Copy error report" copies versions and error messages only. It contains no account data, keys or file contents.

## Known limits
- One level of rollback.
- Built-in apps update with the web app. Separately installed apps are not supported.
- Server-side code updates are not delivered by this system. They need a normal deployment.
- The update source and signing key are configured by the server owner. There is no in-app key management.
- An install that changes the web app needs a reload to take effect. The UI offers the reload.

## Tests
`node --test server/test/update.test.js` covers signature, integrity, file allowlist, compatibility, migration rules, install, failure restoration, rollback and per-account migration.
