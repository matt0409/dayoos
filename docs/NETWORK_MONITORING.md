# Network Monitoring (Phase 25, §10)

```sh
dayo-net monitor                 # 2 s sample (default)
dayo-net monitor --interval 5    # user-chosen interval
```

Rates are computed from **live `/proc/net/dev` counter
deltas** over one sampled interval (download/upload
B/s + human units, per-interface totals, packets,
errors/dropped, operstate/speed context, system uptime).
Counter resets/bounces clamp to 0 and set
`counter_wrapped` instead of producing negative rates.

No daemon, no background polling, no boot autostart —
sampling happens only when you run the command or press
“Sample now” (GUI spinbox selects the interval).
Connection uptime per se isn’t exposed by the kernel
uniformly; system uptime + interface state are shown
instead of inventing a connection clock.

Speed test (opt-in, §12): `dayo-net speedtest <url> --yes`
streams a download file you choose (server displayed,
25 MB cap, hard timeout), plus loopback/gateway ping
latency/loss. Upload is reported **not measured** unless
you configure an echo endpoint — Dayo invents no numbers
and runs nothing continuously.

History: Dayo records *its own actions* (connects,
changes, diagnostics, speed tests) in
`network-history.jsonl`; traffic graphs/history charts
are intentionally minimal in v1 (sample outputs only).
