# GPU & Vulkan on Dayo OS

## Detection (all read-only)

- **GPUs** — Phase 9 Device Manager data (vendor, model,
  renderer, driver where exposed).
- **Vulkan** — ICD manifests in `/usr/share/vulkan/icd.d`
  classified by vendor (Intel ANV, AMD RADV, NVIDIA,
  software llvmpipe…), plus `vulkaninfo --summary` parsing
  when `vulkan-tools` is installed.
- **OpenGL** — renderer string via `glxinfo` when
  `mesa-utils` is present, else the Device Manager field.
- **Missing packages** — per-vendor analysis against the
  real dpkg database (e.g. `mesa-vulkan-drivers` for AMD/
  Intel; NVIDIA gets guidance, not a package list).

Software-only detection (llvmpipe everywhere) is flagged
explicitly: gaming will be very slow until a hardware
driver is in place.

## Drivers — guidance only

Dayo Gaming **never installs graphics drivers**. The
Device Manager (Phase 9) is the driver authority:
environment-aware guidance, explicit confirmation. For
NVIDIA, the running kernel and driver version must agree —
mismatched installs break rendering; follow Device
Manager's recovery guidance if that happens.

## DXVK / VKD3D-Proton

Shipped inside Proton builds (Steam) or installable per
Wine prefix via your launcher. Dayo Gaming does not manage
DLL overrides; Proton handles it per-game automatically.

## Suggested packages (from your sources)

`vulkan-tools`, `mesa-vulkan-drivers`, `mesa-utils`,
`gamemode`, `vlc`, `mpv` are Suggested by `dayoos-gaming`.
MangoHud/Gamescope availability depends on your suite/
sources — the Gaming Center reports what is actually
installed either way.
