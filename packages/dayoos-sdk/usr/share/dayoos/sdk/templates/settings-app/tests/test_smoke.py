"""Template smoke test: manifest loads and entry point is
importable/compilable without a display."""
import json
import py_compile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class SmokeTests(unittest.TestCase):
    def test_dayofile(self):
        data = json.loads((ROOT / "dayo.json").read_text())
        self.assertTrue(data["app_id"])
        self.assertTrue(data["name"])

    def test_entry_compiles(self):
        data = json.loads((ROOT / "dayo.json").read_text())
        entry = ROOT / data["entry_point"]
        self.assertTrue(entry.is_file(), entry)
        if entry.suffix == ".py":
            py_compile.compile(str(entry), doraise=True)


if __name__ == "__main__":
    unittest.main()
