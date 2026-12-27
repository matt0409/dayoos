# MQTT Integration

A minimal MQTT 3.1.1 client over stdlib `socket`/`ssl`
(`paho-mqtt` is not in the Dayo base image):

- CONNECT with username/password, clean session,
  keepalive; CONNACK errors mapped (bad credentials /
  not authorized vs broker unavailable).
- SUBSCRIBE (configured topics only), PUBLISH QoS 0/1
  (QoS 2 refused rather than faked), PINGREQ/PINGRESP.
- TLS: on/off, certificate verification via system trust
  store or a configured `ca_file`; no silent downgrade —
  the config you set is what status shows.
- Bounded reconnect with re-subscription.

## Safety rules

- **Publish allowlist**: publishing is refused unless the
  topic is under a configured `mqtt.publish_prefixes`
  entry (`home/lab/#` allows `home/lab/x`, not
  `home2/x`). Empty allowlist = publish nothing.
- Subscriptions come from `mqtt.subscribe_topics`
  (default `homeassistant/#` for HA discovery).
- Dayo runs **no broker** and never exposes one; point
  this at your own broker (Mosquitto on your LAN is the
  expected pairing — mosquitto.org). No broker is
  reachable until you configure host/port/credentials.
- Wildcard publish topics are rejected client-side.

## Home Assistant discovery

Discovery configs on `homeassistant/<component>/<id>/config`
are parsed into inventory records (name, manufacturer,
model, unique_id, state/command/availability topics) —
fields come only from the payload. Retained messages are
the broker's business; Dayo sees what you subscribe to.

## ACL awareness

Broker ACLs still apply — Dayo's allowlist is a second,
client-side gate, not a replacement. Give the Dayo MQTT
user least-privilege credentials on your broker (read
discovery prefixes; write only prefixes you intend).

## Testing status

Proven against a local stub broker speaking real MQTT
frames (auth accept/reject, subscribe, QoS1 publish with
PUBACK, ping). Against a real Mosquitto broker:
**NOT TESTED** in this sandbox (tool absent).
