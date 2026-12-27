"""Dayo Cloud (Phase 21) — optional cloud ecosystem & device sync.

Design invariants (enforced in code, not just docs):
- Everything is OFF/unconfigured by default; the OS works
  fully offline and without any account.
- No Dayo-operated backend exists: Dayo ID is an OIDC
  *client* for an issuer the user configures (§2 of the
  brief: do not invent a backend).
- Tokens live in the system Secret Service (keyring) or,
  failing that, only in process memory — never plaintext
  on disk (unlike generic API keys, refresh tokens are
  account credentials).
- File sync never silently overwrites: conflicts preserve
  both sides; deletes propagate only when the other side
  is unchanged since the last sync.
- LAN sharing requires receiver confirmation with a pairing
  code; received files are hashed, path-sanitised, and
  never executed.

Modules: config, credentials, account, devices, providers,
sync_engine, settings_sync, backup_link, sharing, clipboard,
remote, audit, engine.
"""

CLOUD_VERSION = "1.0.0"

__all__ = ["CLOUD_VERSION"]
