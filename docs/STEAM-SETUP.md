# Steam Setup on Dayo OS

Steam is Valve's proprietary client. **Dayo OS does not
bundle or redistribute Steam** — it is not part of the ISO
and the Gaming Center never downloads it. License terms:
store.steampowered.com/about and the Steam Subscriber
Agreement govern your use.

## Installing Steam

1. Open the **Dayo App Center** and search `steam`, or
   install from Valve directly (store.steampowered.com/about).
   Availability depends on the software sources you have
   enabled — Dayo ships none of them pre-enabled silently.
2. Launch Steam once and sign in (your account, your
   password — Dayo Gaming never sees credentials).
3. Dayo Gaming Center then detects `~/.local/share/Steam`
   (or `~/.steam`) and your installed games appear in the
   Library tab automatically.

## What Dayo Gaming does with Steam

- Reads `libraryfolders.vdf` + `appmanifest_*.acf` to list
  installed games with real sizes (read-only).
- Launches via `steam steam://rungameid/<id>` with your
  configured launch wrappers (GameMode/MangoHud envs).
- Shows compatibility per game (local DB → optional
  ProtonDB community data, labelled).
- Proton builds under `compatibilitytools.d` are listed by
  name (Valve Proton, GE-Proton, …) in Runtimes.

## Storage

Game sizes in the Library come from Steam's `SizeOnDisk`
records. Library folders are managed by Steam itself;
Dayo Gaming only reports usage.

## Updates

Steam self-updates through Valve's client. Dayo Update
Center handles OS packages; Steam runtime updates are
Steam's own.
