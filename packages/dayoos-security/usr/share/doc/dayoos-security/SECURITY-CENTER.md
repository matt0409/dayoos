# Dayo Security Center

Dayo Security Center (`dayo-security-center`, CLI: `dayo-security`)
surfaces real Linux security mechanisms — nftables, ClamAV,
Flatpak/AppArmor, LUKS, Secure Boot variables, apt signature
verification — with honest states: **enabled, disabled,
unsupported, unknown, degraded, warning, attention**. There is no
numeric security score (by design — unlike risks cannot be
weighted into one honest number) and no simulated protection.

## Overview (assessment)

Each control row shows its measured state and evidence:
firewall, security updates (Phase 11 classification by source
archive), LUKS encryption, Secure Boot, AppArmor, SELinux
(unsupported on Debian — AppArmor is the MAC framework), ClamAV
signature freshness, screen lock, autologin, kernel module
signing, package-repo trust, and compat runtimes. **No row is
ever inferred from a name.**

## Firewall (nftables)

Single manager — Dayo does not stack ufw/firewalld on top of
nftables. Defaults shipped by the ISO: inbound **deny** (loopback
and replies to your own connections allowed), outbound allow,
forward drop. You edit a *desired* config (policies + rules by
direction/protocol/port/source-CIDR/interface); nothing changes
live until you press **Apply**, which:

1. shows lockout-risk warnings (e.g. inbound deny with no SSH
   allow; outbound deny breaking DNS/updates) and requires
   explicit acknowledgement for risky configs;
2. records the previous `/etc/nftables.conf` for **Restore**;
3. syntax-checks with `nft -c`, applies, and enables the unit
   (administrator authentication via pkexec/polkit).

Per-application egress rules are not offered because nftables
cannot attribute connections to binaries reliably (that needs
eBPF/cgroup tooling Dayo does not fake); per-user/service rules
belong in your own nftables policy. **Restore previous config**
is always available if an apply goes wrong.

## Antivirus (ClamAV)

On-demand scanning only (clamscan/clamdscan when installed) —
**no real-time protection is claimed**. Signature freshness is
reported from the database files; enable FreshClam (App Center)
to download signatures. Detections are listed, never deleted or
moved automatically. **Quarantine** (explicit confirmation)
moves a file into `~/.local/share/dayoos/security/quarantine/`
with a recorded SHA-256; restore refuses to overwrite, and
permanent removal is a separate explicit action. Antivirus
scanning does not guarantee complete malware protection.

## Apps & Permissions

Flatpak inventory with real permission data from
`flatpak info --show-permissions` (network, sockets, devices).
**Revoke network** is enforceable (`flatpak override
--noshare=network`) and reversible (`--share=network`). Native
.deb apps run unsandboxed unless their package ships AppArmor
profiles — shown honestly, with AppArmor/SELinux global status.
Wine/Waydroid/Darling are detected via the Compatibility Center
and never modified here.

## Privacy

Real controls only: microphone presence + runtime mute via
PipeWire/PulseAudio (`pactl`), cameras reported (the OS has no
global camera kill-switch to fake a toggle with), telemetry
status (popularity-contest — not installed by default; if you
install it, the Center can set `PARTICIPATE=no`), location
service status (geoclue not installed by default). Per-app
microphone/sandbox capabilities are visible in Apps &
Permissions (Flatpak `pulseaudio` socket etc.). The Center
never transmits collected data anywhere.

## Network

Listening ports with owning processes (from `/proc/net` + fd
inodes), established-connection endpoints, DNS configuration
(incl. systemd-resolved stub detection), interface states.
Ordinary listeners are shown factually — never labelled
malicious without evidence.

## Accounts

Interactive users, administrator group membership, sudoers.d
filenames, password *policy* values from login.defs, faillock/
pwquality presence, KDE screen-lock and SDDM autologin status,
active sessions (loginctl), recent/failed logins (`last`/`lastb`
where readable). **Password hashes are never read** — the
engine does not open `/etc/shadow`.

## Encryption & Integrity

LUKS detection (lsblk crypt devices, crypttab, root-on-mapper)
with plain guidance — an unencrypted install says so, and no
tool here converts existing storage silently or stores recovery
keys. Integrity: Secure Boot (mokutil or EFI variable), kernel
module-signing enforcement + lockdown, repository `trusted=yes`
scan (signature-verification bypass), critical file modes
(stat-only: shadow/gshadow/sudoers). Kernel security settings
are reported, never auto-changed; Secure Boot/signature
verification are never disabled to make drivers work.

## Logs, updates, notifications, backup

- **Logs**: Security Center history, journal (auth/firewall,
  redacted), `/var/log/dpkg.log` events.
- **Security Updates**: Phase 11 engine classification
  (security authority = source archive); one click opens the
  Update Center.
- **Notifications**: optional daily user timer
  (`dayo-security-notify.timer`, enable with
  `systemctl --user enable --now dayo-security-notify.timer`)
  that notifies only on *changes* (firewall became disabled,
  signatures went stale) — deduped, no alarm spam.
- **Backup**: security-configuration backup via Dayo Backup
  (Phase 6, system scope, administrator) — existing backups are
  never overwritten; restore from Backup Manager.

## CLI essentials

```bash
dayo-security assess
dayo-security firewall preview
dayo-security firewall add --direction in --action allow --protocol tcp --port 22 --source 192.168.1.0/24
dayo-security firewall apply --yes --acknowledge-risk
dayo-security firewall restore --yes
dayo-security scan ~/Downloads
dayo-security apps
dayo-security accounts
dayo-security integrity
dayo-security logs auth
```
