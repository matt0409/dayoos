# Firewall Integration (Phase 25, §8)

## One firewall, one owner

Dayo ISO runs nftables driven solely by **Security
Center** (`dayo_security`, Phase 14): confirmed apply
via pkexec helper, lockout warnings, restore-previous.
Network Center **delegates** — it never runs UFW/
firewalld, never flushes rules, and never becomes a
second executor.

```sh
dayo-net firewall status
dayo-net firewall enable --yes
dayo-net firewall disable --yes --acknowledge-risk
```

Enable/disable rebuild the desired config through the
Security engine: validation + its warnings first;
DENY/DISABLED lockout warnings require
`--acknowledge-risk` (GUI checkbox). Recovery is
Security Center → Restore previous configuration —
Network Center cannot undo a lockout for you, which is
why confirmation is mandatory.

## Rules

Desired-state rules (direction/action/port) are staged
and validated via the engine
(`firewall.add_rule`/`remove_rule` in `dayo_net.firewall`);
staging alone changes no kernel rules — apply happens
through Security Center's executor. Import/export of
rule sets is the Security Center desired-config file
(per-user state), not a separate format invented here.

## Limits

Delegation contract tested with a stub engine recording
calls + real-engine status read (nft absent in sandbox →
honest UNSUPPORTED state). Live kernel rule changes are
Security Center Phase 14 territory (pkexec helper),
**NOT HARDWARE-TESTED** in this sandbox.
