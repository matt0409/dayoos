# Dayo OS Phase 14 — Security audit (pre-implementation)

Date: 2026-12-27. Distribution: Debian 13 (trixie) default / Ubuntu
26.04 spike. Desktop: KDE Plasma + SDDM. This audit records the
verified starting point; every Phase 14 feature maps to a gap here.

## Verified current state

| Area | Finding |
|---|---|
| Firewall | **None.** No nftables/ufw/firewalld in either ISO list; sandbox `nft` absent; `/etc/nftables.conf` is the Debian stock flush template. Inbound ports are unfiltered by default. |
| Malware protection | **None.** No clamav/freshclam in lists; no scanner binary in sandbox. |
| Secure Boot | Components ship (shim-signed in lists; make-iso extracts Debian-signed shim/GRUB). No mokutil in lists; boot unverified (Phase 12). |
| Disk encryption | cryptsetup **not** in lists (no LUKS tooling for detection); Calamares config in Phase 10 does not force encryption. No claim of encrypted installs is possible today. |
| AppArmor | Not explicit in lists (pulled by base deps on Debian; `/etc/apparmor.d` present on dev host). No status reporting anywhere. SELinux: not on Debian (unsupported by design). |
| Package signing | apt signature verification intact (Signed-By keyrings; App Center gates repos to HTTPS and Phase 11 classifies security updates by archive). No `trusted=yes` audit exists. |
| Accounts | polkit actions ship per-package; sudo in base. No login-history, faillock, screen-lock or autologin reporting. Password hashes never touched (policy: stat-only). |
| Privacy | PipeWire + pipewire-pulse in lists (pactl binary via pulseaudio-utils not listed). No telemetry package in lists (popularity-contest absent → nothing to disable; report presence if user installs). No geoclue in lists. |
| Network visibility | Device Manager lists interfaces; no listening-port/process or DNS status view. |
| Logs | journald + dpkg.log exist; no centralized security-event view. Our own packages record history (App Center/Updates), security actions will join that pattern. |
| Updates | Phase 11 Update Center classifies security updates by source archive (`apt-cache policy` authority) — Security Center reuses `check_updates()` verbatim. |
| Installer/ISO | Secure-ish defaults today: signed shim pool, SHA256SUMS + manifest (Phase 12), no secrets in ISO (keys/passwords never written by build). Firewall defaults: none (gap). |
| Backup | Phase 6 config backups (scope=system needs root) — reused for security-config backup/restore guidance. Borg passphrase handling already avoids plaintext storage (Phase 6). |

## Gaps Phase 14 closes

Single-manager nftables firewall with lockout warnings + recorded
rollback; ClamAV on-demand scanning + quarantine (never auto-delete,
never claimed real-time); Flatpak permission inventory + enforceable
network revoke; account/login/screen-lock/autologin reporting
(hash-free); LUKS detection + guidance (no silent enabling);
integrity checks (Secure Boot, module signing, repo trusted=yes,
critical file modes); listening-port/DNS visibility; centralized
log viewer (journal + dpkg.log + own history, redacted); transparent
assessment **without an invented numeric score**; deduped desktop
notifications via a user timer; ISO defaults via hook 98 +
`nftables`/`clamav`/`clamav-freshclam`/`cryptsetup`/`mokutil`/
`pulseaudio-utils`/`apparmor` list additions (freshclam service
**not** auto-enabled — signature DB downloads on user enable).

## Sandbox limits (honesty constraints)

No nft/clamscan/flatpak/pactl/mokutil/cryptsetup binaries, no
systemd bus, no EFI variables, no Docker/QEMU. All parsers are
fixture-tested; all privileged flows are fake-runner tested; real
firewall enforcement, real scans, and Secure Boot state remain
host-verification items (Phase 12 gate).
