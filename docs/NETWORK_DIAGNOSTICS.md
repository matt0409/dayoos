# Network Diagnostics (Phase 25, §11)

```sh
dayo-net diag ping 127.0.0.1
dayo-net diag all 192.168.1.1        # ping + dns + ip + route
dayo-net diag tcp example.com 443
dayo-net diag http https://example.com/
dayo-net diag traceroute example.com # needs traceroute pkg
dayo-net diag mtu 192.168.1.1        # DF size sweep -> implied MTU
dayo-net why-disconnected            # detected vs possible causes
```

## Safety model

Every tool is a validated argv list via structured
execution — **no shell concatenation**; targets must be
hostname/IP (shell metachars/spaces rejected before
argv), counts/timeouts are clamped, output capped.
Parsers extract loss/RTT for ping; results include
execution status + stderr tail + elapsed time.

## Tool availability (honest)

`ping`/`ss`/`ip` come with the base system; `traceroute`,
`tracepath`, `dig` are **not in the ISO lists** — when
absent the tool reports unavailable with App Center
guidance instead of failing obscurely. Caveats stated
in results: ICMP filtering can skew ping/MTU results;
`traceroute` needs its package; HTTP check uses HEAD
(some servers refuse HEAD — status is still reported).

Sandbox-proven live: loopback ping (0% loss, real RTT),
closed-port TCP refusal, target validation, parsers
(fake outputs), MTU sweep argv. External-network
diagnostics against real services are
**IMPLEMENTED BUT NOT HARDWARE-TESTED** here (only
loopback is meaningful in the sandbox).
