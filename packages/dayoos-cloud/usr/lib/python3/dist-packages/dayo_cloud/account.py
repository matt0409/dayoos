"""Dayo ID account client (Phase 21, §2).

An OpenID Connect *client* for an issuer the user
configures — Dayo operates no account backend, and none
is invented here. Flow: discovery → Authorization Code
with PKCE (S256) → token exchange → userinfo; sign-out
revokes the refresh token at the issuer when a revocation
endpoint is advertised.

State machine (honest at every step):
  not_configured → configured (issuer set) →
  awaiting_code (authorize URL built) → signed_in
  (tokens in Secret Service / memory) → signed_out.

The browser interaction itself happens outside the SDK
(the user authenticates at their issuer); the SDK builds
the URL and exchanges the returned code. Passwords never
touch Dayo code.
"""

import base64
import hashlib
import json
import secrets
import time
import urllib.error
import urllib.parse
import urllib.request

from . import audit, config as _cfg, credentials as _creds

_ACCESS = "dayo_id.access_token"
_REFRESH = "dayo_id.refresh_token"
_PROFILE = "dayo_id.profile"


class AccountError(Exception):
    pass


def _http(method, url, data=None, headers=None, timeout=20):
    body = None
    hdrs = dict(headers or {})
    if data is not None:
        body = urllib.parse.urlencode(data).encode()
        hdrs.setdefault("Content-Type",
                        "application/x-www-form-urlencoded")
    request = urllib.request.Request(url, data=body,
                                     headers=hdrs, method=method)
    with urllib.request.urlopen(request,
                                timeout=timeout) as resp:
        return resp.status, resp.read().decode("utf-8", "replace")


def pkce_pair():
    """(code_verifier, S256 code_challenge) per RFC 7636."""
    verifier = secrets.token_urlsafe(48)
    digest = hashlib.sha256(verifier.encode()).digest()
    challenge = base64.urlsafe_b64encode(digest) \
        .rstrip(b"=").decode()
    return verifier, challenge


def discover(issuer, http=None):
    """Fetch /.well-known/openid-configuration from issuer."""
    if not issuer:
        raise AccountError("no issuer configured")
    url = issuer.rstrip("/") + \
        "/.well-known/openid-configuration"
    fetch = http or _http
    try:
        status, text = fetch("GET", url)
    except (urllib.error.URLError, OSError) as exc:
        raise AccountError(f"discovery failed: {exc}")
    if status != 200:
        raise AccountError(f"discovery HTTP {status}")
    try:
        doc = json.loads(text)
    except ValueError as exc:
        raise AccountError(f"discovery not JSON: {exc}")
    for field in ("authorization_endpoint", "token_endpoint"):
        if not doc.get(field):
            raise AccountError(
                f"discovery missing {field}")
    return doc


def build_authorize_url(discovery_doc, client_id, redirect_uri,
                        scopes, state=None, verifier=None):
    """Authorization URL + PKCE verifier to keep for exchange."""
    verifier = verifier or pkce_pair()[0]
    digest = hashlib.sha256(verifier.encode()).digest()
    challenge = base64.urlsafe_b64encode(digest) \
        .rstrip(b"=").decode()
    state = state or secrets.token_urlsafe(24)
    params = {
        "response_type": "code",
        "client_id": client_id,
        "redirect_uri": redirect_uri,
        "scope": " ".join(scopes or ["openid"]),
        "state": state,
        "code_challenge": challenge,
        "code_challenge_method": "S256",
    }
    url = discovery_doc["authorization_endpoint"] + "?" \
        + urllib.parse.urlencode(params)
    return {"url": url, "code_verifier": verifier,
            "state": state}


def exchange_code(discovery_doc, client_id, code, verifier,
                  redirect_uri, http=None):
    fetch = http or _http
    try:
        status, text = fetch(
            "POST", discovery_doc["token_endpoint"],
            data={
                "grant_type": "authorization_code",
                "code": code,
                "client_id": client_id,
                "redirect_uri": redirect_uri,
                "code_verifier": verifier,
            })
    except (urllib.error.URLError, OSError) as exc:
        raise AccountError(f"token exchange failed: {exc}")
    if status != 200:
        raise AccountError(f"token endpoint HTTP {status}: "
                           f"{text[:200]}")
    tokens = json.loads(text)
    if not tokens.get("access_token"):
        raise AccountError("token response has no "
                           "access_token")
    store = _creds.set_token(_ACCESS, tokens["access_token"])
    if tokens.get("refresh_token"):
        _creds.set_token(_REFRESH, tokens["refresh_token"])
    audit.record("account.sign_in",
                 "tokens stored",
                 backend=store.get("backend"),
                 expires_in=tokens.get("expires_in"))
    return {"signed_in": True, "token_type": tokens.get(
                "token_type", "Bearer"),
            "expires_in": tokens.get("expires_in"),
            "credential_backend": store.get("backend"),
            "has_refresh_token": bool(
                tokens.get("refresh_token"))}


def fetch_userinfo(discovery_doc, http=None):
    endpoint = discovery_doc.get("userinfo_endpoint")
    if not endpoint:
        raise AccountError("issuer advertises no "
                           "userinfo_endpoint")
    token = _creds.get_token(_ACCESS)
    if not token:
        raise AccountError("not signed in")
    fetch = http or _http
    try:
        status, text = fetch(
            "GET", endpoint,
            headers={"Authorization": f"Bearer {token}"})
    except (urllib.error.URLError, OSError) as exc:
        raise AccountError(f"userinfo failed: {exc}")
    if status != 200:
        raise AccountError(f"userinfo HTTP {status}")
    profile = json.loads(text)
    # Cache only non-sensitive profile claims for display.
    shown = {k: profile[k] for k in
             ("sub", "name", "preferred_username", "email")
             if k in profile}
    _creds.set_token(_PROFILE, json.dumps(shown))
    return shown


def sign_out(discovery_doc=None, http=None):
    """Revoke refresh token (when advertised) + drop local
    tokens. Always clears local state."""
    revoked = False
    refresh = _creds.get_token(_REFRESH)
    if discovery_doc and discovery_doc.get(
            "revocation_endpoint") and refresh:
        fetch = http or _http
        try:
            status, _text = fetch(
                "POST", discovery_doc["revocation_endpoint"],
                data={"token": refresh,
                      "token_type_hint": "refresh_token"})
            revoked = status == 200
        except Exception:  # noqa: BLE001 - local sign-out wins
            revoked = False
    _creds.delete_token(_ACCESS)
    _creds.delete_token(_REFRESH)
    _creds.delete_token(_PROFILE)
    _creds.clear_session()
    audit.record("account.sign_out",
                 "local tokens cleared",
                 revoked_at_issuer=revoked)
    return {"signed_out": True,
            "revoked_at_issuer": revoked,
            "detail": "local tokens cleared"
                      + ("; refresh token revoked at issuer"
                         if revoked else
                         "; issuer revocation unavailable "
                         "or not advertised — tokens are "
                         "dead locally and expire per issuer")}


def status(config=None):
    cfg = config or _cfg.load_config()
    account = cfg.get("account") or {}
    issuer = account.get("issuer", "")
    token = _creds.get_token(_ACCESS)
    profile = None
    raw = _creds.get_token(_PROFILE)
    if raw:
        try:
            profile = json.loads(raw)
        except ValueError:
            profile = None
    if not issuer:
        state = "not_configured"
    elif token:
        state = "signed_in"
    else:
        state = "configured"
    return {
        "state": state,
        "issuer": issuer or None,
        "client_id_configured": bool(account.get("client_id")),
        "signed_in": bool(token),
        "has_refresh_token": bool(_creds.get_token(_REFRESH)),
        "profile": profile,
        "credential_backend": _creds.backend(),
        "detail": {
            "not_configured": "Dayo ID is optional and not "
                              "configured. Set an OIDC issuer "
                              "you trust in Cloud settings; "
                              "Dayo operates no account server.",
            "configured": "Issuer configured — complete "
                          "sign-in in your browser (the SDK "
                          "builds the authorize URL; your "
                          "password stays at the issuer).",
            "signed_in": "Signed in. Tokens are held by the "
                         "system Secret Service"
                         + (" (keyring)."
                            if _creds.backend()
                            == "secret-service" else
                            " in memory only this session "
                            "(no Secret Service found)."),
        }[state],
    }
