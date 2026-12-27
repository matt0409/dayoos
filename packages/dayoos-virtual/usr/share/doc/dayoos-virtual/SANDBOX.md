# Sandbox environments

Bubblewrap-first isolation for testing applications
(including suspicious files and Wine installers):

| Profile | Home | Network | For |
|---|---|---|---|
| readonly-app | hidden | blocked | untrusted binaries |
| net-app | hidden | allowed | apps that need network |
| dev-project | project dir bound rw | allowed | building/running project code |
| disposable | tmpfs (vanishes) | blocked | throwaway tests, crash debugging |
| wine-test | tmpfs + scratch | blocked | Wine prefixes (needs wine) |

```sh
dayo-virt sandbox-plan readonly-app -- firefox
dayo-virt sandbox-run disposable --timeout 120 -- ./suspicious.bin
dayo-virt sandbox-run dev-project --project ~/myapp -- python3 src/main.py
```

Guarantees and limits:

- System directories are read-only; home is unbound
  except for the explicit project bind; env is
  scrubbed of SSH/GPG/D-Bus session secrets.
- Personal folders, keys, browser profiles and host
  credentials are never shared automatically.
- **A sandbox reduces risk; it does not guarantee
  complete protection** against kernel exploits or
  misconfigured profiles.
- Firejail is used automatically when Bubblewrap is
  absent (subset of options).
