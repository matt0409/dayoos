# Home Assistant Integration

Dayo Smart Home talks to **your** Home Assistant instance
over its official APIs:

- REST: `GET /api/`, `/api/config`, `/api/states`,
  `/api/services`; `POST /api/services/<domain>/<service>`
  — via `http.client`, TLS verified by default
  (`homeassistant.verify_tls`), bearer-token auth.
- WebSocket (`/api/websocket`): auth handshake,
  `subscribe_events` (live `state_changed`), areas and
  entity-registry commands, service calls — a minimal
  RFC 6455 client over stdlib sockets/TLS (the
  `websockets` library is not in the Dayo base image).

Docs: home-assistant.io, developers.home-assistant.io
(REST + WebSocket API references).

## Setup

1. In Home Assistant: create a long-lived access token
   (Profile → Security).
2. `dayo-home ha configure --url http://homeassistant.local:8123`
3. `dayo-home ha set-token` (prompted, never in argv/logs;
   stored in Secret Service or memory only).
4. `dayo-home ha status`, `dayo-home ha entities`,
   `dayo-home ha scenes`, `dayo-home ha automations`,
   `dayo-home ha areas` (areas uses the WebSocket API).

## Controls

```bash
dayo-home control light turn_on light.kitchen
dayo-home control lock unlock lock.front_door          # rc 3: confirmation required
dayo-home control lock unlock lock.front_door --yes    # confirmed
```

Every call passes the safety classifier
(`IOT_SECURITY.md`); results report what HA actually
answered (changed states or its error verbatim shape) —
Dayo never pretends success.

## Reconnection & monitoring

The WebSocket client retries with bounded backoff
(`connect_and_auth(attempts=…)`) and tracks attempts/
last error; REST status shows reachability, version, and
TLS verification state. Failures degrade to honest
status text — the desktop is never blocked.

## Testing status

Proven against a local stub HA (REST + WS incl. auth
failure and a live `state_changed` event). Against a real
Home Assistant instance: **NOT TESTED** (no instance in
the build sandbox). Tokens are test fixtures only in the
test suite.
