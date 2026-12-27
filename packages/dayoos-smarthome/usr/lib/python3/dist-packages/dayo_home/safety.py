"""High-risk action classification (Phase 22, §10).

Every device control passes through here before anything
executes. Rules:

- high risk (explicit confirmation, always named to the
  user): locks, alarm panels, garage/door covers,
  water heaters, ovens, climate setpoints, turning
  automations off, activating unknown scenes is low.
- blocked: camera snapshot/stream/media playback and any
  recording-adjacent service unless the user has granted
  camera authorization in config (`camera_grant`).
- medium: switches/plugs (unknown load), covers in
  general, scenes/automation toggles.
- low: lights, media players, sensors (read-only domain
  services), scene activation.

The classifier looks at Home Assistant domain/service
names plus device_class attributes when provided. It is
deliberately conservative: unknown domains default to
medium, never low.
"""

HIGH_RISK_DOMAINS = {"lock", "alarm_control_panel",
                     "water_heater", "oven"}
HIGH_RISK_SERVICES = {
    ("climate", "set_temperature"),
    ("climate", "set_hvac_mode"),
    ("cover", "open_cover"), ("cover", "close_cover"),
}
MEDIUM_DOMAINS = {"switch", "cover", "fan", "valve",
                  "humidifier", "input_boolean"}
CAMERA_DOMAINS = {"camera"}
CAMERA_BLOCKED_SERVICES = {"snapshot", "stream",
                           "play_stream", "record"}


def classify(domain, service, entity_id="",
             attributes=None, camera_grant=False):
    domain = (domain or "").lower()
    service = (service or "").lower()
    attrs = attributes or {}
    device_class = attrs.get("device_class", "")

    if domain in CAMERA_DOMAINS:
        if camera_grant:
            return {"risk": "medium",
                    "requires_confirmation": True,
                    "reason": "camera access was explicitly "
                              "granted by you; still "
                              "confirmation-gated"}
        return {"risk": "blocked",
                "requires_confirmation": True,
                "reason": "camera activation is blocked "
                          "until you grant camera access "
                          "(§10: never activate cameras "
                          "without explicit authorization)"}

    if service in CAMERA_BLOCKED_SERVICES:
        return {"risk": "blocked",
                "requires_confirmation": True,
                "reason": f"service '{service}' can "
                          f"capture media; blocked by "
                          f"safety policy"}

    if domain in HIGH_RISK_DOMAINS:
        return {"risk": "high",
                "requires_confirmation": True,
                "reason": f"'{domain}' entities can affect "
                          f"physical safety/security"}
    if (domain, service) in HIGH_RISK_SERVICES:
        return {"risk": "high",
                "requires_confirmation": True,
                "reason": f"{domain}.{service} changes "
                          f"physical state"}
    if domain == "cover" and device_class in (
            "garage", "door", "gate", "window"):
        return {"risk": "high",
                "requires_confirmation": True,
                "reason": f"cover with device_class "
                          f"'{device_class}'"}
    if domain == "automation" and service in (
            "turn_off", "toggle", "trigger"):
        needs = service != "turn_on"
        return {"risk": "high" if needs else "medium",
                "requires_confirmation": needs,
                "reason": "automation change affects "
                          "scheduled behaviour"}
    if domain == "climate":
        return {"risk": "medium",
                "requires_confirmation": True,
                "reason": "climate changes affect comfort/"
                          "energy; confirm setpoints"}
    if domain in MEDIUM_DOMAINS:
        return {"risk": "medium",
                "requires_confirmation": False,
                "reason": f"'{domain}' may drive an "
                          f"unknown physical load"}
    if domain in ("light", "scene", "media_player",
                  "remote", "script"):
        return {"risk": "low", "requires_confirmation": False,
                "reason": f"routine {domain} control"}
    if domain.startswith("sensor") or domain.startswith(
            "binary_sensor") or domain in (
            "update", "device_tracker", "person"):
        return {"risk": "low", "requires_confirmation": False,
                "reason": "read-mostly domain"}
    return {"risk": "medium", "requires_confirmation": False,
            "reason": f"unknown domain '{domain}' — "
                      f"treated cautiously"}
