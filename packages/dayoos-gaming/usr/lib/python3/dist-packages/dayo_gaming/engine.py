"""Dayo Gaming engine facade (Phase 18).

Used by both ``dayo-gaming`` (CLI) and ``dayo-gaming-center``
(GUI). Every subsystem degrades to an honest "unavailable"
state instead of raising; the facade aggregates them into one
overview. Nothing here installs proprietary runtimes, changes
firewall/DNS/security state, overclocks, or fabricates data.
"""

import os
import time

from . import (compatdb, config as _cfg, controllers, entertainment,
               gamingmode, graphics, library, network, performance,
               runtimes, streaming)


class GamingError(Exception):
    pass


def audit_path():
    return _cfg.data_home() / "audit.log"


def audit_event(kind, detail):
    try:
        path = audit_path()
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        stamp = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        existed = path.exists()
        with path.open("a") as fh:
            fh.write(f"{stamp} {kind}: {detail}\n")
        if not existed:
            try:
                os.chmod(path, 0o600)
            except OSError:
                pass
    except OSError:
        pass


def read_audit(lines=100):
    path = audit_path()
    if not path.is_file():
        return []
    try:
        rows = path.read_text(errors="replace").splitlines()
    except OSError:
        return []
    return rows[-lines:] if lines else rows


class GamingEngine:
    def __init__(self, config=None):
        self.config = config if config is not None \
            else _cfg.load_config()

    # -- runtimes -------------------------------------------------------- #
    def runtimes(self):
        extra = self.config.get("steam_roots") or []
        return runtimes.all_statuses(extra)

    def install_plan(self, runtime_id):
        return runtimes.install_plan(runtime_id)

    def proton_tools(self):
        return runtimes.list_proton_tools(
            self.config.get("steam_roots") or [])

    def create_prefix(self, name, confirm=False):
        if not confirm:
            raise GamingError(
                "creating a Wine prefix needs confirmation")
        plan = runtimes.create_prefix_argv(name)
        import subprocess
        audit_event("wine-prefix", f"create {name}")
        proc = subprocess.run(plan["argv"], env={
            **os.environ, **plan["env"]}, timeout=600)
        return {**plan, "returncode": proc.returncode}

    # -- library ---------------------------------------------------------- #
    def library(self, extra_roots=None):
        roots = extra_roots or (self.config.get("steam_roots") or [])
        return library.full_library(roots)

    def launch_game(self, name_or_appid, confirm_tools=True,
                    launcher=None):
        lib = self.library()
        game = None
        for entry in lib["games"]:
            if name_or_appid in (entry.get("name"),
                                 entry.get("appid")):
                game = entry
                break
        if game is None:
            raise GamingError(
                f"game {name_or_appid!r} not found in the "
                f"detected library ({lib['count']} entries)")
        plan = performance.build_launch_plan(
            game["launch_argv"], self.config.get("launch", {}))
        argv = plan["argv"]
        env_overlay = plan["env"]
        audit_event("launch",
                    f"{game['name']} via {game.get('source')} "
                    f"tools={plan['applied']}")
        if launcher is None:
            import subprocess
            env = {**os.environ, **env_overlay}
            subprocess.Popen(argv, env=env,
                             stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL,
                             start_new_session=True)
        else:
            launcher(argv, env_overlay)
        library.record_launch(game["name"], game.get("source"),
                              argv)
        return {"launched": True, "game": game["name"],
                "source": game.get("source"),
                "plan": plan,
                "compat": compatdb.compat_for(
                    name=game["name"],
                    appid=game.get("appid"), config=self.config)}

    def add_custom_game(self, name, argv):
        entry = library.add_custom_entry(name, argv)
        audit_event("library", f"added custom entry {name}")
        return entry

    def remove_custom_game(self, name):
        removed = library.remove_custom_entry(name)
        if removed:
            audit_event("library", f"removed custom entry {name}")
        return removed

    def launch_history(self, limit=50):
        return library.launch_history(limit)

    # -- compatibility ------------------------------------------------------ #
    def compat_lookup(self, name=None, appid=None):
        return compatdb.compat_for(name=name, appid=appid,
                                   config=self.config)

    def compat_rate(self, name, label, **kwargs):
        entry = compatdb.upsert_local_entry(name, label, **kwargs)
        audit_event("compat", f"rated {name} -> {label}")
        return entry

    # -- graphics / controllers ---------------------------------------------- #
    def graphics(self):
        return graphics.graphics_report()

    def controllers(self):
        return controllers.controllers_report()

    # -- performance / gaming mode -------------------------------------------- #
    def performance(self):
        return {
            "tools": performance.tool_statuses(),
            "system": performance.system_summary(),
            "fps": performance.fps_status(),
        }

    def launch_plan(self, argv):
        return performance.build_launch_plan(
            argv, self.config.get("launch", {}))

    def gaming_mode_status(self):
        return gamingmode.status()

    def gaming_mode_apply(self, confirm=False):
        result = gamingmode.apply(config=self.config,
                                  confirm=confirm)
        audit_event("gaming-mode",
                    f"applied ({result.get('profile_note')})")
        return result

    def gaming_mode_restore(self, confirm=False):
        result = gamingmode.restore(config=self.config,
                                    confirm=confirm)
        audit_event("gaming-mode",
                    f"restored ({'; '.join(result.get('notes', []))})")
        return result

    # -- network / entertainment / streaming ----------------------------------- #
    def network_diagnostics(self, target="1.1.1.1"):
        return network.diagnose(target)

    def entertainment(self):
        return {
            "players": entertainment.player_statuses(),
            "associations": entertainment.associations(),
        }

    def media_scan(self, probe=False):
        return entertainment.scan_media(probe=probe)

    def streaming(self):
        steam = runtimes.steam_status(
            self.config.get("steam_roots") or [])
        return streaming.streaming_report(
            steam_available=steam["available"])

    # -- aggregate -------------------------------------------------------------- #
    def overview(self):
        runtimes_now = self.runtimes()
        lib = self.library()
        compat_entries = compatdb.list_local_entries()
        return {
            "product": "Dayo Gaming Center",
            "runtimes": runtimes_now,
            "library": {"count": lib["count"],
                        "by_source": lib["by_source"],
                        "total_size_bytes":
                            lib["total_size_bytes"]},
            "compat_entries": len(compat_entries),
            "graphics": self.graphics(),
            "controllers": controllers.controllers_report(),
            "performance": self.performance(),
            "gaming_mode": gamingmode.status(),
            "entertainment_players": [
                p for p in entertainment.player_statuses()
                if p["available"]],
            "streaming": self.streaming(),
            "network": {"interfaces":
                        network.interfaces(),
                        "dns_servers": network.dns_servers()},
            "notes": [
                "Steam/Proton payloads are never bundled or "
                "downloaded by Dayo Gaming; runtimes are "
                "detected and guided.",
                "Compatibility entries from ProtonDB are "
                "community data, always labelled as such.",
            ],
        }

    def doctor(self):
        ov = self.overview()
        return {
            "runtimes": {
                k: ({"available": v.get("available"),
                     "detail": v.get("detail")}
                    if isinstance(v, dict) else v)
                for k, v in ov["runtimes"].items()},
            "library_count": ov["library"]["count"],
            "graphics": ov["graphics"],
            "controllers": ov["controllers"]["detail"],
            "performance_tools": ov["performance"]["tools"],
            "gaming_mode": ov["gaming_mode"],
            "history_entries": len(self.launch_history(1000)),
        }
