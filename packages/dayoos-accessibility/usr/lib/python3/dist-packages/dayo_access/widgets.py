"""Reusable accessibility helpers for Dayo GUI apps (§14).

Small, honest helpers: AT-SPI accessible names/descriptions
on semantic controls, a stronger focus ring stylesheet
for Dayo's own apps (there is no system-wide KDE focus
width key), and a button factory. Imported lazily (Qt) so
headless tooling never needs PyQt6. Dayo apps should call
`annotate()` on every interactive widget; ARIA is a web
technology and is deliberately NOT applied to native Qt
controls.
"""

from . import config as _cfg


def annotate(widget, accessible_name, description=""):
    """Set AT-SPI name/description on a Qt widget."""
    try:
        widget.setAccessibleName(accessible_name)
        if description:
            widget.setAccessibleDescription(description)
    except Exception:  # noqa: BLE001 - non-Qt doubles
        pass
    return widget


def accessible_button(text, slot=None, tooltip="",
                      accessible_name=None, description=""):
    from PyQt6.QtWidgets import QPushButton  # noqa: PLC0415
    button = QPushButton(text)
    if tooltip:
        button.setToolTip(tooltip)
    annotate(button, accessible_name or text,
             description or tooltip or text)
    if slot is not None:
        button.clicked.connect(slot)
    return button


def apply_focus_ring(app, width=None):
    """Apply the recorded focus-ring width to a Dayo app.

    System-wide KDE has no global focus-width key, so this
    is scoped to Dayo's own GUIs (honest PARTIAL for §3)."""
    if width is None:
        try:
            state = _cfg.load_state()
            width = (state.get("settings") or {}).get(
                "focus_ring_width", 2)
        except Exception:  # noqa: BLE001
            width = 2
    width = int(max(1, min(6, width or 2)))
    app.setStyleSheet(
        app.styleSheet()
        + f"\n*:focus {{ outline: none; "
          f"border: {width}px solid #087BFF; }}\n")
    return width


def min_contrast_pair_is_readable(fg_luminance,
                                  bg_luminance):
    """WCAG 2.2 relative-contrast helper (ratio >= 4.5 for
    normal text). Luminance inputs are 0..1 relative
    luminances — guidelines for Dayo designers, see
    ACCESSIBILITY_DEVELOPER_GUIDE.md."""
    hi, lo = max(fg_luminance, bg_luminance), \
        min(fg_luminance, bg_luminance)
    ratio = (hi + 0.05) / (lo + 0.05)
    return {"ratio": round(ratio, 2),
            "aa_normal_text": ratio >= 4.5,
            "aa_large_text": ratio >= 3.0}
