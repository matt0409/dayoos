"""Dayo Smart Home & IoT integration (Phase 22).

Optional, off by default. Dayo connects only to services
the user configures (their own Home Assistant instance,
their own MQTT broker); it operates no cloud, opens no
listener, and starts no background service. Simulated or
test devices are never presented as real household
devices — inventory comes only from real configured
sources, each entry labelled with its source.
"""

SMARTHOME_VERSION = "1.0.0"
PACKAGE = "dayoos-smarthome"
