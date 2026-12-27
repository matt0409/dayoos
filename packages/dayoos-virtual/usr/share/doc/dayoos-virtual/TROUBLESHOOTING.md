# Troubleshooting

**"kvm_ready: false"** — run `dayo-virt caps`. Usual
causes: CPU flags missing (check BIOS/UEFI VT-x
setting), `/dev/kvm` absent (load `kvm_intel`/`kvm_amd`),
or the user not in the `kvm` group (re-login after
adding).

**Libvirt unreachable** — the session URI
(`qemu:///session`) needs only the user-level libvirtd
(`libvirtd-user`/`virt-dbus`); the system URI needs
the `libvirtd` service. Dayo defaults to session.

**VM starts then dies instantly** —
`dayo-virt vm-info <name>` plus `virsh -c
qemu:///session dumpxml <name>`; common causes are a
missing ISO path or OVMF not installed for UEFI.

**Container runtime refused** — `dayo-virt
ct-runtime`: Podman rootless needs working user
namespaces (`dayo-virt caps` shows the probe);
Docker needs socket/group access.

**Sandbox launch refused** — Bubblewrap/firejail not
installed, or (wine-test) wine missing. `sandbox-plan`
shows the exact argv that would run.

**AI explanations** — `dayo-virt ai-error "<paste>"`
classifies real tool output locally; `ai-recommend
<guest>` sizes VMs from live host caps; LLMs only
with your consent and a configured Phase 17 provider.
