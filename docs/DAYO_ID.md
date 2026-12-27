# Dayo ID

Dayo ID is an **optional** sign-in based on OpenID Connect
(OIDC) / OAuth 2.0 Authorization Code flow with PKCE.
Dayo OS ships the *client only*. **No Dayo-operated
identity backend exists**, and this phase does not invent
one: you point Dayo ID at an OIDC issuer you trust (for
example a self-hosted identity provider, or a public one
whose terms you accept) and register a client there.

## What is implemented (client)

- Discovery: `GET {issuer}/.well-known/openid-configuration`
- Authorization Code + PKCE (S256) authorize URL building
- Code exchange at the token endpoint (public client)
- `userinfo` fetch (only `sub`, name, preferred username,
  email are cached locally)
- Sign-out: refresh-token revocation at the issuer when the
  endpoint is advertised, then local token clearing —
  always, even if revocation fails
- Device registration payload builder (local data only)

CLI:

```bash
dayo-cloud account configure --issuer https://idp.example.com --client-id my-client
dayo-cloud account authorize-url     # prints URL + keep-private code_verifier
# sign in at the issuer, copy code=... from the redirect
dayo-cloud account exchange --code <code> --verifier <verifier>
dayo-cloud account userinfo
dayo-cloud account signout
```

## Token storage

Tokens are stored via the Secret Service (GNOME Keyring /
KWallet) when available, **memory-only otherwise**. There
is deliberately no plaintext file fallback for tokens
(contrast: Phase 17's credential store has a 0600 file
fallback for AI provider keys; refresh tokens deserve
better, so Dayo Cloud refuses to write them to disk in
cleartext). Access tokens expire per the issuer; refresh
tokens are revocable via sign-out and from the issuer's
side (device/session management lives at your issuer).

## Backend requirements (if you run one)

Any conforming OIDC provider works. For a *Dayo-operated*
backend (not built, not operated): it would need standard
endpoints (discovery, authorization, token, userinfo,
revocation), PKCE S256 support, TLS, refresh-token
rotation, per-device session listing/revocation UI, and
account deletion. That deployment is out of scope here
and is **NOT IMPLEMENTED** — functions depending on it are
labelled "deployment-required" wherever they appear.

## Limits

- No password is ever collected or stored by Dayo code.
- No account can be created inside Dayo OS; registration
  happens at your issuer.
- Nothing works until you configure an issuer — by design.
