"""Automations, scenes and schedules via Home Assistant
(Phase 22, §9).

Dayo integrates with HA's own automation engine instead
of duplicating it: listing comes from entity states,
activation/toggling goes through HA services (gated by
the safety classifier in engine.control). Creating or
editing automation *definitions* is NOT IMPLEMENTED —
modern Home Assistant exposes no stable REST CRUD for
them; use the HA interface (documented honestly).
"""

from . import audit

DOMAINS = {"automation": "automations", "scene": "scenes",
           "schedule": "schedules", "script": "scripts"}


def _name(state):
    attrs = state.get("attributes") or {}
    return attrs.get("friendly_name") \
        or state.get("entity_id", "")


def _summarize(state, kind):
    attrs = state.get("attributes") or {}
    return {
        "entity_id": state.get("entity_id"),
        "name": _name(state),
        "kind": kind,
        "state": state.get("state"),
        "last_triggered": attrs.get("last_triggered"),
        "mode": attrs.get("mode"),
        "source": "home-assistant",
    }


def list_by_kind(states, kind):
    domain = kind[:-1] if kind.endswith("s") else kind
    if kind == "automations":
        domain = "automation"
    elif kind == "scenes":
        domain = "scene"
    elif kind == "schedules":
        domain = "schedule"
    elif kind == "scripts":
        domain = "script"
    return [_summarize(s, kind) for s in states or []
            if (s.get("entity_id") or "").startswith(
                domain + ".")]


def all_listings(states):
    return {kind: list_by_kind(states, kind)
            for kind in DOMAINS.values()}


def history(limit=50):
    """Our audit trail for automation/scene actions."""
    return [e for e in audit.read(limit * 2)
            if str(e.get("event", "")).startswith(
                ("automation.", "scene.", "control."))][:limit]


CREATION_NOTE = (
    "Creating/editing automation definitions is NOT "
    "IMPLEMENTED in Dayo Smart Home Center: Home Assistant "
    "has no stable public REST API for automation CRUD. "
    "Create and edit automations in Home Assistant's own "
    "interface; they appear here immediately for "
    "monitoring, activation, and toggling.")
