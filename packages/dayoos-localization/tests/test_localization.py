"""Phase 24 localization tests — stdlib only, no KDE/display.

Runs the real dayo_i18n engine, PO catalogs, verified
packs, KDE-format writes (verified-INI round trips), and
the dayo-lang CLI. Live Plasma/SDDM/Calamares rendering,
IME text entry and real font glyphs are NOT TESTED in
this sandbox (no display, no ibus/fcitx5, no fc-list);
font detection falls back to filename scanning here.
"""

import datetime as _dt
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(
    0, str(ROOT / "usr/lib/python3/dist-packages"))


class LocalizationBase(unittest.TestCase):
    def setUp(self):
        self._tmpdir = tempfile.mkdtemp(prefix="dayo24-")
        self.addCleanup(shutil.rmtree, self._tmpdir,
                        ignore_errors=True)
        self.home = Path(self._tmpdir) / "home"
        self.home.mkdir()
        self._env = {
            "HOME": str(self.home),
            "DAYO_LANG_HOME":
                str(Path(self._tmpdir) / "cfg"),
            "DAYO_LANG_DATA":
                str(Path(self._tmpdir) / "data"),
        }
        self._saved = {k: os.environ.get(k) for k in self._env}
        os.environ.update(self._env)
        self.addCleanup(self._restore_env)

    def _restore_env(self):
        for key, value in self._saved.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value

    def run_cli(self, *args, expect=None):
        cmd = [sys.executable, str(ROOT / "usr/bin/dayo-lang"),
               *args]
        env = dict(os.environ)
        lib = str(ROOT / "usr/lib/python3/dist-packages")
        env["PYTHONPATH"] = lib + os.pathsep + \
            env.get("PYTHONPATH", "")
        proc = subprocess.run(cmd, capture_output=True,
                              text=True, env=env, timeout=60)
        if expect is not None:
            self.assertEqual(
                proc.returncode, expect,
                msg=f"{args}: rc={proc.returncode} "
                    f"stderr={proc.stderr}")
        return proc


class CatalogTests(LocalizationBase):
    def test_en_master_complete(self):
        from dayo_i18n import contrib
        report = contrib.full_report()
        self.assertEqual(report["master_keys"], 42)
        self.assertEqual(
            report["languages"]["en"]["coverage_percent"],
            100)

    def test_fil_full_coverage_file(self):
        # File-complete only — "fully supported" still
        # needs a native-speaker review and live testing.
        from dayo_i18n import contrib
        report = contrib.full_report()
        self.assertEqual(
            report["languages"]["fil"]["coverage_percent"],
            100)
        self.assertEqual(
            report["languages"]["fil"]["missing"], [])
        self.assertEqual(
            report["languages"]["fil"]
            ["placeholder_mismatches"], [])

    def test_es_partial_honest(self):
        from dayo_i18n import contrib
        report = contrib.full_report()
        entry = report["languages"]["es"]
        self.assertGreater(entry["coverage_percent"], 0)
        self.assertLess(entry["coverage_percent"], 100)
        self.assertTrue(entry["missing"])

    def test_ar_partial_honest(self):
        from dayo_i18n import contrib
        report = contrib.full_report()
        entry = report["languages"]["ar"]
        self.assertGreater(entry["coverage_percent"], 0)
        self.assertLess(entry["coverage_percent"], 100)
        self.assertTrue(entry["missing"])

    def test_no_catalog_claims_full_support(self):
        from dayo_i18n import engine
        catalog = engine.language_catalog()
        self.assertIsInstance(catalog, dict)
        for entry in catalog["languages"]:
            self.assertFalse(entry["claimed_supported"])
            self.assertTrue(entry["coverage_note"])

    def test_fil_active_translation(self):
        from dayo_i18n import translate
        tr = translate.Translator(["fil"])
        self.assertEqual(tr.tr("Apply"), "Ilapat")
        self.assertEqual(tr.tr("Timezone"), "Sona ng Oras")

    def test_es_fallback_for_missing(self):
        from dayo_i18n import translate
        tr = translate.Translator(["es"])
        # translated entry
        self.assertEqual(tr.tr("Apply"), "Aplicar")
        # untranslated entry falls back to English
        self.assertEqual(tr.tr("Remove language"),
                         "Remove language")

    def test_unknown_language_falls_back_to_en(self):
        from dayo_i18n import translate
        tr = translate.Translator(["de"])
        self.assertEqual(tr.tr("Apply"), "Apply")

    def test_ph_selector_matches_fil_file(self):
        from dayo_i18n import translate
        tr = translate.Translator(["fil_PH", "en"])
        self.assertEqual(tr.tr("Apply"), "Ilapat")

    def test_chain_tags(self):
        from dayo_i18n.catalog import chain_tags
        self.assertEqual(chain_tags("fil_PH"),
                         ["fil_PH", "fil", "en"])
        self.assertEqual(chain_tags("zh_Hans_CN"),
                         ["zh_Hans_CN", "zh", "en"])
        self.assertEqual(chain_tags(["en"]), ["en"])
        self.assertEqual(chain_tags(None), ["en"])

    def test_plural_en(self):
        from dayo_i18n import translate
        tr = translate.Translator(["en"])
        self.assertEqual(
            tr.ngettext("%(n)d file changed",
                        "%(n)d files changed", 1),
            "1 file changed")
        self.assertEqual(
            tr.ngettext("%(n)d file changed",
                        "%(n)d files changed", 5),
            "5 files changed")

    def test_plural_ar_six_forms(self):
        from dayo_i18n import translate
        tr = translate.Translator(["ar"])
        one = tr.ngettext("%(n)d language pack installed",
                          "%(n)d language packs installed", 1)
        self.assertIn("حزمة لغة واحدة", one)
        two = tr.ngettext("%(n)d language pack installed",
                          "%(n)d language packs installed", 2)
        self.assertIn("حزمتا", two)

    def test_plural_fil(self):
        from dayo_i18n import translate
        tr = translate.Translator(["fil"])
        self.assertEqual(
            tr.ngettext("%(n)d language pack installed",
                        "%(n)d language packs installed", 2),
            "2 mga pack ng wika ang na-install")

    def test_po_parser_fuzzy_counts_missing(self):
        from dayo_i18n import catalog
        parsed = catalog.parse_po(
            '#, fuzzy\nmsgid "Apply"\nmsgstr "Aplicar"\n\n'
            'msgid "Undo"\nmsgstr "Deshacer"\n')
        self.assertIn((None, "Apply"), parsed["fuzzy"])
        self.assertNotIn((None, "Undo"), parsed["fuzzy"])

    def test_catalog_msgid_set_matches_master(self):
        from dayo_i18n import catalog
        master = catalog.load_po_file(
            ROOT / "usr/share/dayoos-i18n/en.po")
        for lang in ("fil", "es", "ar"):
            parsed = catalog.load_po_file(
                ROOT / f"usr/share/dayoos-i18n/{lang}.po")
            self.assertEqual(
                sorted(parsed["entries"].keys()),
                sorted(master["entries"].keys()),
                msg=f"{lang}.po keys drift from en master")


class LocaleFormatTests(LocalizationBase):
    def test_registry(self):
        from dayo_i18n import locales
        self.assertEqual(len(locales.LANGUAGES), 17)
        en = locales.language_info("en")
        self.assertTrue(en["known"])
        self.assertEqual(en["direction"], "ltr")
        ar = locales.language_info("ar")
        self.assertEqual(ar["direction"], "rtl")
        self.assertEqual(
            locales.language_info("zh")["endonym"],
            "简体中文")
        self.assertEqual(
            locales.language_info("fil")["english_name"],
            "Filipino")

    def test_format_date_examples(self):
        from dayo_i18n import locales
        dt = _dt.datetime(2026, 12, 27, 13, 5)
        self.assertEqual(
            locales.format_date(dt, "en_US"), "12/27/2026")
        self.assertEqual(
            locales.format_date(dt, "de_DE"), "27.12.2026")
        self.assertEqual(
            locales.format_date(dt, "ja_JP"), "2026/12/27")
        self.assertEqual(
            locales.format_date(dt, "fr_FR"), "27/12/2026")

    def test_format_time_12_24(self):
        from dayo_i18n import locales
        dt = _dt.datetime(2026, 12, 27, 13, 5)
        self.assertEqual(locales.format_time(dt, "en_US"),
                         "01:05 PM")
        self.assertEqual(locales.format_time(dt, "de_DE"),
                         "13:05")

    def test_format_number_grouping(self):
        from dayo_i18n import locales
        n = 1234567.89
        self.assertEqual(locales.format_number(n, "en_US"),
                         "1,234,567.89")
        self.assertEqual(locales.format_number(n, "de_DE"),
                         "1.234.567,89")
        self.assertEqual(
            locales.format_number(1234567.89, "hi_IN"),
            "12,34,567.89")

    def test_format_currency(self):
        from dayo_i18n import locales
        self.assertEqual(
            locales.format_currency(1234.5, "en_US"),
            "$1,234.50")
        self.assertEqual(
            locales.format_currency(1234.5, "es_ES"),
            "1.234,50 €")
        self.assertEqual(
            locales.format_currency(1234.5, "en_PH"),
            "₱1,234.50")

    def test_arabic_indic_digits(self):
        from dayo_i18n import locales
        self.assertEqual(
            locales.format_number(1234.5, "ar_EG"),
            "١٬٢٣٤٫٥")

    def test_buddhist_year(self):
        from dayo_i18n import locales
        dt = _dt.datetime(2026, 12, 27)
        self.assertIn(
            "2569", locales.format_date(dt, "th_TH"))

    def test_plural_categories(self):
        from dayo_i18n import locales
        self.assertEqual(locales.plural_category("ar", 0),
                         "zero")
        self.assertEqual(locales.plural_category("ar", 2),
                         "two")
        self.assertEqual(locales.plural_category("ru", 1),
                         "one")
        self.assertEqual(locales.plural_category("ru", 3),
                         "few")
        self.assertEqual(locales.plural_category("ru", 7),
                         "many")
        self.assertEqual(locales.plural_category("ja", 5),
                         "other")

    def test_region_independent_of_language(self):
        from dayo_i18n import locales
        # Filipino language with US region formats as US,
        # not Philippines.
        dt = _dt.datetime(2026, 12, 27, 13, 5)
        self.assertEqual(
            locales.format_date(dt, "fil_US"), "12/27/2026")
        self.assertIn(
            "₱", locales.format_currency(1, "fil_PH"))

    def test_week_start_and_measurement(self):
        from dayo_i18n import locales
        self.assertEqual(
            locales.week_start("en_US"), "sunday")
        self.assertEqual(
            locales.week_start("de_DE"), "monday")
        self.assertEqual(
            locales.measurement_system("en_US"),
            "imperial")
        self.assertEqual(
            locales.measurement_system("en_GB"), "metric")


class RtlFontTests(LocalizationBase):
    def test_rtl_languages(self):
        from dayo_i18n import rtl
        self.assertTrue(rtl.is_rtl("ar"))
        self.assertTrue(rtl.is_rtl("he_IL"))
        self.assertFalse(rtl.is_rtl("fil"))
        self.assertFalse(rtl.is_rtl("en"))

    def test_directional_icons_mirror(self):
        from dayo_i18n import rtl
        self.assertEqual(
            rtl.directional_icon("forward", "ar"),
            "go-previous")
        self.assertEqual(
            rtl.directional_icon("forward", "en"),
            "go-next")
        self.assertEqual(
            rtl.directional_icon("back", "ar"), "go-next")
        # non-directional names pass through unchanged
        self.assertEqual(
            rtl.directional_icon("go-home", "ar"),
            "go-home")

    def test_bidi_wrap(self):
        from dayo_i18n import rtl
        wrapped = rtl.bidi_wrap("Dayo العربية Settings")
        self.assertIn("‎", wrapped)

    def test_font_scripts(self):
        from dayo_i18n import fonts
        self.assertIn("Noto Sans Arabic", str(
            fonts.SCRIPT_FAMILIES["Arab"]))

    def test_font_script_report_shape(self):
        from dayo_i18n import fonts
        report = fonts.script_report("ar")
        self.assertEqual(report["language"], "ar")
        self.assertTrue(report["scripts"])
        self.assertIn("Arab",
                      [s["script"] for s in report["scripts"]])
        self.assertIn("missing_glyph_risk", report)
        self.assertIn("suggested_packages", report)

    def test_cjk_script_report(self):
        from dayo_i18n import fonts
        report = fonts.script_report("ja")
        self.assertIn("Jpan",
                      [s["script"] for s in report["scripts"]])


class SystemApplyTests(LocalizationBase):
    def test_set_languages_writes_env(self):
        from dayo_i18n import engine, config
        result = engine.set_languages(["fil", "en"])
        self.assertTrue(result["applied"])
        self.assertEqual(
            result["languages"][:2], ["fil", "en"])
        state = config.load_state()
        self.assertEqual(state["languages"][:2],
                         ["fil", "en"])
        env = Path(self.home / ".config" / "plasma-workspace"
                   / "env" / "10-dayo-locale.sh")
        self.assertTrue(env.exists())
        content = env.read_text()
        self.assertIn("export LANG=fil_PH.UTF-8", content)
        self.assertIn("export LANGUAGE=", content)
        self.assertIn("fil", content)

    def test_set_languages_appends_en_fallback(self):
        from dayo_i18n import engine, config
        engine.set_languages(["es"])
        chain = config.load_state()["languages"]
        self.assertEqual(chain[-1], "en")

    def test_set_languages_rejects_garbage(self):
        from dayo_i18n import engine
        with self.assertRaises(Exception):
            engine.set_languages(["xx!bad"])

    def test_kde_translations_verified(self):
        from dayo_i18n import engine, system as _system
        engine.set_languages(["fil", "en"])
        kdeglobals = self.home / ".config" / "kdeglobals"
        self.assertTrue(kdeglobals.exists())
        ini = _system._read_ini(kdeglobals)
        self.assertEqual(
            ini["Translations"]["Language"], "fil:en")
        langs = ini["Translations"]["Languages"]
        self.assertIn("fil_PH", langs)
        self.assertIn("en_US", langs)

    def test_set_region(self):
        from dayo_i18n import engine, config
        result = engine.set_region("PH")
        self.assertTrue(result["applied"])
        state = config.load_state()
        self.assertEqual(state["region"], "PH")
        preview = result["preview"]
        self.assertIn("₱", preview["currency"])

    def test_set_region_rejects_garbage(self):
        from dayo_i18n import engine
        with self.assertRaises(Exception):
            engine.set_region("Philippines")

    def test_set_keyboard_writes_kwinrc(self):
        from dayo_i18n import engine, system as _system
        result = engine.set_keyboard(["us", "ph"])
        self.assertTrue(result["applied"])
        kwinrc = self.home / ".config" / "kwinrc"
        ini = _system._read_ini(kwinrc)
        self.assertEqual(ini["Xkb"]["Layout"], "us,ph")

    def test_set_keyboard_rejects_unknown(self):
        from dayo_i18n import engine
        with self.assertRaises(Exception):
            engine.set_keyboard(["not-a-layout"])

    def test_set_timezone_validates(self):
        from dayo_i18n import engine
        result = engine.set_timezone("Asia/Manila")
        self.assertEqual(result["timezone"], "Asia/Manila")
        with self.assertRaises(Exception):
            engine.set_timezone("Mars/Olympus")

    def test_input_method_env(self):
        from dayo_i18n import engine
        result = engine.set_input_method("ibus")
        self.assertTrue(result["applied"])
        env = Path(self.home / ".config" / "plasma-workspace"
                   / "env" / "10-dayo-locale.sh").read_text()
        self.assertIn("GTK_IM_MODULE=ibus", env)

    def test_language_change_preserves_other_prefs(self):
        from dayo_i18n import engine, config
        engine.set_region("PH")
        engine.set_keyboard(["us"])
        engine.set_languages(["fil", "en"])
        state = config.load_state()
        self.assertEqual(state["region"], "PH")
        self.assertEqual(state["keyboard_layouts"], ["us"])

    def test_audit_no_text_stored(self):
        from dayo_i18n import engine, config, audit
        engine.set_languages(["fil", "en"])
        lines = audit.read(10)
        self.assertTrue(lines)
        blob = json.dumps(lines)
        self.assertNotIn("Ilapat", blob)
        self.assertIn("fil", blob)

    def test_intent_language(self):
        from dayo_i18n import engine, config
        result = engine.handle_intent(
            "change language to Filipino")
        self.assertEqual(result["intent"], "set_language")
        self.assertTrue(result["executed"])
        state = config.load_state()
        self.assertEqual(state["languages"][0], "fil")

    def test_intent_keyboard_japanese(self):
        from dayo_i18n import engine, config
        result = engine.handle_intent(
            "set keyboard to Japanese")
        self.assertEqual(result["intent"], "set_keyboard")
        state = config.load_state()
        self.assertEqual(state["keyboard_layouts"], ["jp"])

    def test_intent_24h(self):
        from dayo_i18n import engine, config
        result = engine.handle_intent("24-hour clock")
        self.assertEqual(result["intent"], "clock24")
        state = config.load_state()
        self.assertEqual(state["clock24"], True)

    def test_intent_timezone_ambiguous(self):
        from dayo_i18n import engine
        result = engine.handle_intent(
            "change timezone to Manila")
        # "Manila" appears in Asia/Manila only.
        self.assertEqual(result["intent"], "set_timezone")
        self.assertTrue(result["executed"])
        result2 = engine.handle_intent(
            "change timezone to America")
        self.assertEqual(result2["intent"], "set_timezone")
        self.assertFalse(result2["executed"])
        self.assertTrue(result2["candidates"])

    def test_intent_explain_readonly(self):
        from dayo_i18n import engine, config
        before = config.load_state()
        result = engine.handle_intent(
            "explain error in Spanish")
        self.assertEqual(result["intent"], "explain")
        self.assertFalse(result.get("executed", True))
        self.assertEqual(config.load_state(), before)

    def test_explain_with_ai_is_readonly(self):
        from dayo_i18n import engine, config
        before = config.load_state()
        out = engine.explain_with_ai("missing glyph",
                                     engine.overview())
        self.assertIsInstance(out, dict)
        self.assertEqual(config.load_state(), before)
        # Never claims to have changed anything.
        self.assertNotIn("applied successfully",
                         json.dumps(out).lower())


class PackTests(LocalizationBase):
    def test_bundled_packs_listed(self):
        from dayo_i18n import packs
        listed = {p["language"]: p
                  for p in packs.list_packs(
                      coverage_fn=lambda _l: 55)["packs"]}
        self.assertEqual(
            sorted(packs.bundled_packs().keys()),
            ["ar", "es", "fil"])
        self.assertIn("fil", listed)
        self.assertEqual(listed["fil"]["coverage_percent"], 55)

    def test_install_requires_confirmation(self):
        from dayo_i18n import packs
        with self.assertRaises(packs.PackError):
            packs.install_pack("fil", confirm=False)

    def test_install_verified_pack(self):
        from dayo_i18n import packs
        result = packs.install_pack("fil", confirm=True)
        self.assertTrue(result["installed"])
        manifest = Path(self._env["DAYO_LANG_DATA"]) \
            / "catalogs" / "installed-packs.json"
        shipped = packs.installed_files("fil")
        self.assertIn("fil.po", shipped)
        self.assertTrue(manifest.exists())

    def test_install_checksum_mismatch_refused(self):
        from dayo_i18n import packs
        manifest_path = ROOT / "usr/share/dayoos-i18n/packs.json"
        original = manifest_path.read_text()
        tampered = json.loads(original)
        tampered["fil"]["files"]["fil.po"] = "0" * 64
        manifest_path.write_text(json.dumps(tampered))
        try:
            with self.assertRaises(packs.PackError):
                packs.install_pack("fil", confirm=True)
        finally:
            manifest_path.write_text(original)
        # nothing installed from the tampered pack
        self.assertEqual(packs.installed_files("fil"), [])

    def test_remove_pack(self):
        from dayo_i18n import packs
        packs.install_pack("fil", confirm=True)
        result = packs.remove_pack("fil", confirm=True)
        self.assertTrue(result["removed"])
        self.assertEqual(packs.installed_files("fil"), [])

    def test_remove_requires_confirmation(self):
        from dayo_i18n import packs
        with self.assertRaises(packs.PackError):
            packs.remove_pack("fil", confirm=False)

    def test_install_unknown_language(self):
        from dayo_i18n import packs
        with self.assertRaises(packs.PackError):
            packs.install_pack("xx", confirm=True)


class CliTests(LocalizationBase):
    def test_cli_status(self):
        proc = self.run_cli("status", expect=0)
        payload = json.loads(proc.stdout)
        self.assertIn("languages", payload)
        self.assertIn("coverage", payload)

    def test_cli_set_language_and_persistence(self):
        proc = self.run_cli("set-language", "fil,en",
                            expect=0)
        payload = json.loads(proc.stdout)
        self.assertTrue(payload["applied"])
        proc2 = self.run_cli("status", expect=0)
        payload2 = json.loads(proc2.stdout)
        self.assertEqual(
            payload2["languages"][:2], ["fil", "en"])

    def test_cli_formats(self):
        proc = self.run_cli("formats", "de_DE", expect=0)
        payload = json.loads(proc.stdout)
        # dd.MM.yyyy shape for the current year.
        self.assertRegex(payload["date"],
                         r"^\d{2}\.\d{2}\.\d{4}$")
        self.assertTrue(
            payload["date"].endswith(str(_dt.date.today().year)))

    def test_cli_coverage(self):
        proc = self.run_cli("coverage", expect=0)
        payload = json.loads(proc.stdout)
        self.assertEqual(payload["master_keys"], 42)
        self.assertEqual(
            payload["languages"]["fil"]
            ["coverage_percent"], 100)

    def test_cli_packs_no_confirm(self):
        proc = self.run_cli("packs", "install", "fil")
        self.assertEqual(proc.returncode, 3)

    def test_cli_packs_install(self):
        proc = self.run_cli("packs", "install", "fil",
                            "--yes", expect=0)
        payload = json.loads(proc.stdout)
        self.assertTrue(payload["installed"])

    def test_cli_intent(self):
        proc = self.run_cli(
            "intent", "change language to Filipino",
            expect=0)
        payload = json.loads(proc.stdout)
        self.assertEqual(payload["intent"], "set_language")

    def test_cli_unknown_command(self):
        proc = self.run_cli("frobnicate")
        self.assertEqual(proc.returncode, 2)

    def test_cli_help(self):
        self.run_cli("help", expect=0)


class PackagingTests(LocalizationBase):
    def test_desktop_entry(self):
        text = (ROOT / "usr/share/applications/"
                "org.dayoos.LanguageCenter.desktop").read_text()
        self.assertIn("dayo-language-center", text)
        self.assertIn("Categories=Settings", text)

    def test_debian_control(self):
        text = (ROOT / "debian/control").read_text()
        self.assertIn("Package: dayoos-localization", text)
        self.assertIn("Architecture: all", text)

    def test_binaries_executable(self):
        for name in ("dayo-lang", "dayo-language-center"):
            path = ROOT / "usr/bin" / name
            self.assertTrue(path.exists(), name)
            self.assertTrue(
                os.access(path, os.X_OK),
                f"{name} not executable")

    def test_packs_manifest_hashes_match(self):
        import hashlib
        manifest = json.loads(
            (ROOT / "usr/share/dayoos-i18n/packs.json")
            .read_text())
        for lang, pack in manifest.items():
            for filename, digest in pack["files"].items():
                data = (ROOT / "usr/share/dayoos-i18n"
                        / filename).read_bytes()
                self.assertEqual(
                    hashlib.sha256(data).hexdigest(),
                    digest)


if __name__ == "__main__":
    unittest.main()
