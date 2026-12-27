"""Dayo Gaming & Entertainment (Phase 18).

Native gaming environment for Dayo OS: real installed-game
library discovery (Steam manifests, desktop launchers),
runtime detection (Steam/Wine/Proton/Lutris/Heroic/Bottles —
detected and guided, never bundled or silently installed),
Vulkan/GPU analysis, controller inventory, a local
compatibility database (Dayo-tested/user entries plus clearly
labelled ProtonDB community data), gaming performance tools
(GameMode/MangoHud/Gamescope/vkBasalt detection + launch
plans), network diagnostics, an entertainment center for real
media players/libraries, LAN streaming status, and a
reversible Gaming Mode. Nothing is fabricated: absent is
reported absent.
"""

__version__ = "1.0.0"
__all__ = ["engine", "config", "runtimes", "library", "graphics",
           "controllers", "compatdb", "performance", "gamingmode",
           "network", "entertainment", "streaming"]
