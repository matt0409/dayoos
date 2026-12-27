"""Dayo Smart Home engine façade (Phase 22).

Aggregates inventory only from real configured sources
(Home Assistant, MQTT discovery, Zigbee2MQTT bridge
messages, Phase 9 Bluetooth, LAN discovery results the
caller supplies), gates every control through the safety
classifier, and resolves natural-language intents against
the actual inventory — displaying the exact target and
asking for confirmation on sensitive actions. Nothing
here invents a device, a state, or a success.
"""

import json
import re
import shutil
import subprocess

from . import (audit, automations, bluetooth_link,  # noqa: F401
               config as _cfg, credentials, discovery,
               homeassistant as ha, matter, mqtt,
               safety, zigbee)

ENGINE_NAME = "dayo-smarthome"
ENGINE_VERSION = "1.0.0"


class SmartHomeError(Exception):
    pass


# ------------------------------------------------------------------ #
# Clients / status

def make_ha_client(config=None):
    cfg = config or _cfg.load_config()
    ha_cfg = cfg.get("homeassistant") or {}
    return ha.HAClient(
        ha_cfg.get("base_url", ""),
        token_provider=lambda: credentials.get_secret(
            credentials.HA_TOKEN_KEY),
        verify=bool(ha_cfg.get("verify_tls", True)))


def ha_status(config=None, client=None):
    cfg = config or _cfg.load_config()
    if not _cfg.privacy_enabled(cfg, "home_assistant"):
        return {"configured": bool(
                    (cfg.get("homeassistant") or {}).get(
                        "base_url")),
                "enabled": False, "reachable": False,
                "detail": "Home Assistant integration off "
                          "— enable in Integrations"}
    client = client or make_ha_client(cfg)
    status = client.status()
    status["enabled"] = True
    status["token_backend"] = credentials.backend()
    return status


def mqtt_status(config=None):
    cfg = config or _cfg.load_config()
    mqtt_cfg = cfg.get("mqtt") or {}
    return {
        "enabled": _cfg.privacy_enabled(cfg, "mqtt"),
        "configured": bool(mqtt_cfg.get("host")),
        "host": mqtt_cfg.get("host") or None,
        "port": mqtt_cfg.get("port"),
        "use_tls": bool(mqtt_cfg.get("use_tls")),
        "tls_verified": bool(mqtt_cfg.get("verify_tls", True)),
        "username_set": bool(mqtt_cfg.get("username")),
        "password_set": credentials.has_secret(
            credentials.MQTT_PASSWORD_KEY),
        "credential_backend": credentials.backend(),
        "publish_prefixes": mqtt_cfg.get(
            "publish_prefixes") or [],
        "subscribe_topics": mqtt_cfg.get(
            "subscribe_topics") or [],
        "detail": "no broker configured — Dayo never "
                  "exposes or guesses one"
                  if not mqtt_cfg.get("host") else "",
    }


def make_mqtt_client(config=None):
    cfg = config or _cfg.load_config()
    mqtt_cfg = cfg.get("mqtt") or {}
    return mqtt.MqttClient(
        mqtt_cfg.get("host", ""),
        port=mqtt_cfg.get("port", 1883),
        username=mqtt_cfg.get("username", ""),
        password=credentials.get_secret(
            credentials.MQTT_PASSWORD_KEY),
        use_tls=bool(mqtt_cfg.get("use_tls")),
        verify=bool(mqtt_cfg.get("verify_tls", True)),
        ca_file=mqtt_cfg.get("ca_file", ""),
        client_id=mqtt_cfg.get("client_id",
                               "dayo-smarthome"))


def mqtt_connect_test(config=None, collect_seconds=1.5):
    """Connect, subscribe to configured topics, collect
    briefly, disconnect. Reports counts only."""
    cfg = config or _cfg.load_config()
    if not _cfg.privacy_enabled(cfg, "mqtt"):
        return {"connected": False,
                "reason": "MQTT integration disabled"}
    client = make_mqtt_client(cfg)
    mqtt_cfg = cfg.get("mqtt") or {}
    try:
        client.connect_with_retry(attempts=2, backoff=0.3)
        subscribed = []
        for topic in mqtt_cfg.get("subscribe_topics") or []:
            client.subscribe(topic)
            subscribed.append(topic)
        messages = client.poll(timeout=collect_seconds)
        discovered = 0
        for topic, payload in messages:
            if mqtt.parse_discovery(topic, payload):
                discovered += 1
        client.disconnect()
        audit.record("mqtt.test", client.host,
                     subscribed=len(subscribed),
                     messages=len(messages),
                     discovered=discovered)
        return {"connected": True, "host": client.host,
                "subscribed": subscribed,
                "messages_seen": len(messages),
                "discovery_configs_seen": discovered,
                "attempts": client.attempts,
                "detail": "connected to your broker with "
                          "your credentials; disconnected "
                          "after the test"}
    except (mqtt.MqttError, OSError) as exc:
        audit.record("mqtt.test_failed", str(exc)[:200])
        return {"connected": False, "host": client.host,
                "error": str(exc)[:300],
                "attempts": client.attempts,
                "detail": "broker connection failed — see "
                          "TROUBLESHOOTING.md"}


def overview(config=None):
    cfg = config or _cfg.load_config()
    return {
        "engine": ENGINE_NAME, "version": ENGINE_VERSION,
        "home_assistant": ha_status(cfg),
        "mqtt": mqtt_status(cfg),
        "zigbee": {"enabled": _cfg.privacy_enabled(
            cfg, "zigbee"),
            "detail": "via Zigbee2MQTT over your MQTT "
                      "broker (not bundled)"},
        "matter": {"experimental": True,
                   "enabled": _cfg.privacy_enabled(
                       cfg, "matter_experimental"),
                   "detail": "detection only — see "
                             "MATTER_THREAD_SUPPORT.md"},
        "bluetooth": bluetooth_link.status(),
        "discovery": {"enabled": _cfg.privacy_enabled(
            cfg, "lan_discovery"),
            "tools": discovery.tool_status()},
        "favorites": len(cfg.get("favorites") or []),
        "detail": "Smart Home is optional and inert until "
                  "you configure an integration; Dayo "
                  "operates no smart-home cloud.",
    }


# ------------------------------------------------------------------ #
# Inventory

def _ha_entries(states, areas_by_entity=None):
    entries = []
    for state in states or []:
        entity_id = state.get("entity_id") or ""
        domain = entity_id.split(".", 1)[0]
        attrs = state.get("attributes") or {}
        value = state.get("state")
        entries.append({
            "id": entity_id,
            "name": attrs.get("friendly_name") or entity_id,
            "domain": domain,
            "kind": domain,
            "state": value,
            "available": value not in ("unavailable",
                                       "unknown", None),
            "area": (areas_by_entity or {}).get(entity_id),
            "source": "home-assistant",
            "attributes": {k: attrs.get(k) for k in (
                "device_class", "unit_of_measurement",
                "icon") if attrs.get(k) is not None},
        })
    return entries


def inventory(config=None, ha_states=None, mqtt_messages=None,
              discovered=None, areas_by_entity=None):
    """Aggregate from real sources only. Caller supplies
    live data (HA states fetch and MQTT poll are explicit
    user actions done by CLI/GUI); when ha_states is None
    and HA is enabled, states are fetched now."""
    cfg = config or _cfg.load_config()
    devices = []
    notes = []
    if ha_states is None and _cfg.privacy_enabled(
            cfg, "home_assistant") and (
            (cfg.get("homeassistant") or {}).get("base_url")):
        try:
            ha_states = make_ha_client(cfg).states()
        except ha.HAError as exc:
            notes.append(f"Home Assistant unreachable: {exc}")
            ha_states = []
    if ha_states:
        devices.extend(_ha_entries(ha_states,
                                   areas_by_entity))
    seen_mqtt = set()
    for topic, payload in mqtt_messages or []:
        record = mqtt.parse_discovery(topic, payload)
        if record and record["unique_id"] not in seen_mqtt:
            seen_mqtt.add(record["unique_id"])
            devices.append({
                "id": record["unique_id"]
                or record["object_id"],
                "name": record["name"],
                "kind": record["component"],
                "domain": record["component"],
                "state": None,
                "available": None,
                "area": None,
                "manufacturer": record["manufacturer"],
                "model": record["model"],
                "source": "mqtt-discovery",
            })
    zig = zigbee.status(cfg, messages=mqtt_messages)
    for entry in zig["devices"]:
        devices.append({
            "id": entry["ieee_address"]
            or entry["friendly_name"],
            "name": entry["friendly_name"],
            "kind": "zigbee",
            "domain": "zigbee",
            "state": None,
            "available": zig["availability"].get(
                entry["friendly_name"]),
            "area": None,
            "manufacturer": entry.get("vendor"),
            "model": entry.get("model_id"),
            "source": "zigbee2mqtt",
        })
    try:
        for bt in bluetooth_link.paired_devices():
            devices.append({
                "id": bt["address"], "name": bt["name"],
                "kind": "bluetooth", "domain": "bluetooth",
                "state": None, "available": None,
                "area": None,
                "source": "bluetooth (Phase 9)",
            })
    except Exception:  # noqa: BLE001 - BlueZ absent is fine
        pass
    for record in discovered or []:
        devices.append({
            "id": record.get("usn") or record.get("ip")
            or record.get("name"),
            "name": record.get("name") or record.get("ip"),
            "kind": record.get("source", "discovery"),
            "domain": "discovered",
            "state": None, "available": None,
            "area": None,
            "manufacturer": record.get("manufacturer"),
            "model": record.get("model"),
            "ip": record.get("ip"),
            "source": "lan-discovery (unverified)",
        })
    counts = {}
    for entry in devices:
        counts[entry["source"]] = \
            counts.get(entry["source"], 0) + 1
    return {"devices": devices, "counts_by_source": counts,
            "notes": notes,
            "detail": "every entry came from a real "
                      "configured source in this run; no "
                      "simulated devices are shown"}


def offline_devices(inv):
    return [d for d in inv.get("devices", [])
            if d.get("available") is False]


# ------------------------------------------------------------------ #
# Favorites

def set_favorite(entity_ref, on, config=None, save=None):
    cfg = config or _cfg.load_config()
    favorites = list(cfg.get("favorites") or [])
    if on and entity_ref not in favorites:
        favorites.append(entity_ref)
    if not on and entity_ref in favorites:
        favorites.remove(entity_ref)
    cfg["favorites"] = favorites
    if save is None:
        _cfg.save_config(cfg)
    else:
        save(cfg)
    audit.record("favorite.set", entity_ref, on=bool(on))
    return {"favorites": favorites}


def favorite_devices(inv, config=None):
    cfg = config or _cfg.load_config()
    wanted = set(cfg.get("favorites") or [])
    return [d for d in inv.get("devices", [])
            if d.get("id") in wanted]


# ------------------------------------------------------------------ #
# Safety-gated control

def control(domain, service, entity_id=None, data=None,
            confirm=False, config=None, client=None,
            attributes=None):
    """Execute a Home Assistant service call if safety
    allows. Returns a plan/outcome dict; never raises for
    HA failures, never executes blocked or unconfirmed
    high-risk actions."""
    cfg = config or _cfg.load_config()
    verdict = safety.classify(
        domain, service, entity_id or "", attributes,
        camera_grant=bool(cfg.get("camera_grant")))
    target = entity_id or domain
    base = {"target": target, "domain": domain,
            "service": service, "risk": verdict["risk"],
            "reason": verdict["reason"]}
    if verdict["risk"] == "blocked":
        audit.record("control.blocked", target,
                     domain=domain, service=service,
                     reason=verdict["reason"])
        return {**base, "executed": False, "blocked": True,
                "detail": verdict["reason"]}
    if verdict["requires_confirmation"] and not confirm:
        audit.record("control.needs_confirmation", target,
                     domain=domain, service=service,
                     risk=verdict["risk"])
        return {**base, "executed": False,
                "needs_confirmation": True,
                "detail": "explicit confirmation required "
                          "for this action — re-run with "
                          "confirmation to proceed"}
    if not _cfg.privacy_enabled(cfg, "home_assistant"):
        return {**base, "executed": False,
                "reason": "Home Assistant integration "
                          "disabled",
                "detail": "enable it in Integrations "
                          "first"}
    client = client or make_ha_client(cfg)
    try:
        result = client.call_service(domain, service,
                                     entity_id, data)
    except ha.HAError as exc:
        audit.record("control.failed", target,
                     domain=domain, service=service,
                     error=str(exc)[:200])
        return {**base, "executed": False,
                "error": str(exc)[:300],
                "detail": "Home Assistant reported failure "
                          "— nothing was changed on our "
                          "side"}
    audit.record("control.executed", target,
                 domain=domain, service=service,
                 risk=verdict["risk"],
                 confirmed=bool(confirm))
    return {**base, "executed": True,
            "changed_states": len(result or []),
            "detail": f"{domain}.{service} accepted by "
                      f"Home Assistant for {target}"}


# ------------------------------------------------------------------ #
# Natural-language intents (§11) — rule-based, real inventory

def _resolve(inv, query):
    query = (query or "").strip().lower()
    matches = []
    for entry in inv.get("devices", []):
        haystacks = [str(entry.get("id") or "").lower(),
                     str(entry.get("name") or "").lower(),
                     str(entry.get("area") or "").lower()]
        if query and any(query in h for h in haystacks):
            matches.append(entry)
    return matches


def handle_intent(text, config=None, confirm=False,
                  client=None, inv=None):
    cfg = config or _cfg.load_config()
    inv = inv if inv is not None else inventory(cfg)
    text_low = (text or "").lower()

    if "offline" in text_low:
        offline = offline_devices(inv)
        return {"intent": "list_offline",
                "count": len(offline),
                "devices": [{"id": d["id"], "name": d["name"],
                             "source": d["source"]}
                            for d in offline],
                "detail": "devices reporting unavailable "
                          "in the last live inventory"}

    if "connection" in text_low:
        return {"intent": "connection_status",
                "home_assistant": ha_status(cfg, client),
                "mqtt": mqtt_status(cfg),
                "detail": "live configured-service status"}

    if "status" in text_low or "summary" in text_low:
        return {"intent": "status_summary",
                "counts_by_source": inv.get(
                    "counts_by_source"),
                "total": len(inv.get("devices", [])),
                "offline": len(offline_devices(inv)),
                "detail": "from the last live inventory "
                          "fetch"}

    # Scene activation: "activate the movie scene"
    scene_match = re.search(
        r"activat\w*(?:\s+the\s+|\s+my\s+)?(.+?)(?:\s+scene)?\s*$",
        text_low)
    if "scene" in text_low and scene_match:
        query = scene_match.group(1).replace("scene", "") \
            .strip()
        candidates = [d for d in _resolve(inv, query)
                      if d.get("domain") == "scene"] or \
            [d for d in inv.get("devices", [])
             if d.get("domain") == "scene"]
        if len(candidates) == 1:
            return {"intent": "activate_scene",
                    **control("scene", "turn_on",
                              candidates[0]["id"],
                              confirm=confirm, config=cfg,
                              client=client)}
        return {"intent": "activate_scene",
                "executed": False,
                "detail": "scene not uniquely matched",
                "candidates": [c["id"] for c in candidates]}

    # Lock/unlock verbs
    lock_match = re.match(
        r"\s*(lock|unlock)\s+(?:the\s+)?(.+?)\s*$", text_low)
    if lock_match:
        verb, query = lock_match.groups()
        matches = _resolve(inv, query)
        if len(matches) == 1:
            entry = matches[0]
            service = "lock" if verb == "lock" else "unlock"
            return {"intent": verb,
                    **control(entry.get("domain", "lock"),
                              service, entry["id"],
                              confirm=confirm, config=cfg,
                              client=client,
                              attributes=entry.get(
                                  "attributes"))}
        return {"intent": verb, "executed": False,
                "detail": "device not uniquely matched",
                "candidates": [m["id"] for m in matches]}

    # Turn on/off
    turn_match = re.match(
        r"\s*turn\s+(on|off)\s+(?:the\s+)?(.+?)\s*$",
        text_low)
    if turn_match:
        verb, query = turn_match.groups()
        matches = _resolve(inv, query)
        if len(matches) == 1:
            entry = matches[0]
            domain = entry.get("domain") or "switch"
            service = "turn_on" if verb == "on" \
                else "turn_off"
            return {"intent": f"turn_{verb}",
                    "device_will_control": entry["id"],
                    **control(domain, service, entry["id"],
                              confirm=confirm, config=cfg,
                              client=client,
                              attributes=entry.get(
                                  "attributes"))}
        return {"intent": f"turn_{verb}",
                "executed": False,
                "detail": ("no inventory match for "
                           f"{query!r}" if not matches else
                           "multiple matches — be more "
                           "specific"),
                "candidates": [m["id"] for m in matches]}

    if "device" in text_low:
        return {"intent": "list_devices",
                "total": len(inv.get("devices", [])),
                "devices": [{"id": d["id"],
                             "name": d["name"],
                             "state": d.get("state"),
                             "source": d["source"]}
                            for d in inv.get("devices", [])]}

    return {"intent": "unknown", "executed": False,
            "detail": "supported intents: show devices, "
                      "which devices are offline, turn "
                      "on/off <device>, lock/unlock "
                      "<device>, activate <scene>, "
                      "connection status, smart home "
                      "status"}


def explain_with_ai(topic, payload):
    """Read-only Phase 17 explanation; no device action."""
    try:
        import sys
        sys.path.insert(0, "/usr/lib/python3/dist-packages")
        from dayo_ai import engine as ai  # noqa: PLC0415
    except Exception as exc:  # noqa: BLE001
        return {"available": False,
                "detail": f"Dayo AI unavailable: {exc}"}
    try:
        assistant = ai.Assistant()
        report = assistant.status_report()
        usable = [p for p in report.get("providers", [])
                  if p.get("enabled") and p.get("available")]
        if not usable:
            return {"available": False,
                    "detail": "no Dayo AI provider enabled — "
                              "built-in status text is used "
                              "instead"}
        prompt = (
            f"Explain this Dayo OS smart-home {topic} "
            f"status in plain language. Do not suggest "
            f"sharing tokens or credentials:\n"
            + json.dumps(payload, default=str)[:3000])
        result = assistant.ask(prompt)
        answer = ""
        if isinstance(result, dict):
            answer = (result.get("answer") or result.get("text")
                      or result.get("content") or "")
        else:
            answer = str(result)
        return {"available": bool(answer),
                "explanation": answer,
                "note": "AI text only — no device was "
                        "controlled."}
    except Exception as exc:  # noqa: BLE001
        return {"available": False,
                "detail": f"AI explanation unavailable: {exc}"}


# ------------------------------------------------------------------ #
# Notifications (Phase 19-style, local toggle-gated)

def maybe_notify(kind, title, body, config=None):
    cfg = config or _cfg.load_config()
    toggles = cfg.get("notifications") or {}
    if not toggles.get(kind):
        return {"sent": False,
                "reason": f"notifications.{kind} disabled"}
    if not shutil.which("notify-send"):
        return {"sent": False,
                "reason": "notify-send not available"}
    try:
        proc = subprocess.run(
            ["notify-send", "--app-name=Dayo Smart Home",
             title, body], capture_output=True, text=True,
            timeout=15)
        return {"sent": proc.returncode == 0,
                "returncode": proc.returncode}
    except (OSError, subprocess.SubprocessError) as exc:
        return {"sent": False, "reason": str(exc)}
