# Network Security & Privacy (Phase 25, §15)

## Posture

- **Single managers**: NM for connections, Security
  Center (nftables) for firewall. Network Center
  delegates firewall applies with confirmations,
  lockout warnings and restore — it never flushes or
  stacks a second firewall.
- **Secrets**: Wi-Fi/proxy/VPN passwords are never
  stored, displayed or logged by Dayo (audit scrub
  redacts secret *values*, tested; history records
  actions/SSIDs only). NM/plasma-nm own secret storage.
- **Audit**: `network-audit.jsonl` + action history
  record configuration changes with timestamps
  (per-user, 0700 data dir). No traffic content, no
  packet capture in v1 — capture would need explicit
  authorization + a capture engine; neither is claimed.
- **DNS/VPN privacy**: custom DNS and VPN routing
  trade-offs are stated in-product (`DNS_MANAGEMENT.md`,
  `VPN_INTEGRATION.md`); kill switch honestly NOT
  IMPLEMENTED (reliable) rather than a false promise.
- **Profiles**: public/private classification follows
  NM connection settings + Security Center firewall
  posture; Network Center surfaces both, invents no
  “threat score”. Suspicious-connection detection is
  limited to *visible listeners* (`ss`) and interface
  error/drop counters — no malware/intrusion claim is
  made (ClamAV/secure-stack claims stay in Security
  Center, Phase 14).

## Privilege model

Reads are unprivileged (/sys, /proc, ip/ss). Changes go
through NM (polkit) or Security Center's pkexec helper.
Backups precede risky applies; rollback settings are
returned. Diagnostics use structured argv with timeouts.
