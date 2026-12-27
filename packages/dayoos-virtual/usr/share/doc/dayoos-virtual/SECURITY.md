# Security recommendations

- **Least privilege**: the GUI/CLI never run as root.
  VMs default to the per-user libvirt session;
  containers default to rootless Podman; sandboxes
  run as your user with scrubbed environments.
- **Polkit**: system-scope libvirt (`qemu:///system`)
  and package installs go through the existing
  polkit/App Center flows — Dayo never prompts for a
  password it then keeps.
- **Exposure gates**: bridged networks, host-network
  containers and published ports all confirm first.
- **Images**: verify digests after pulls; pin by
  digest for anything you depend on; remember a
  digest proves identity, not safety.
- **Sandbox honesty**: Bubblewrap is a seatbelt, not
  a force field. Keep the kernel updated; don't give
  untrusted code the networked/home-bound profiles.
- **Secrets**: container spec files are plain JSON —
  keep real secrets in your keyring/secret files,
  never in specs, env exports, or backups. Backups
  containing specs inherit that sensitivity.
- **Audit**: every lifecycle/exposure/backup action
  lands in `~/.local/share/dayoos/virtual/virtual-audit.jsonl`
  (names and flags only, never file contents).
- Dayo never disables Secure Boot, the firewall, or
  kernel hardening as part of virtualization setup.
