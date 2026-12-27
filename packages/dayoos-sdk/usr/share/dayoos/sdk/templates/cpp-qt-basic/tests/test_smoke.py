"""Smoke test for the C++ template: manifest + sources exist.
Compilation itself is host-verified (needs qt6-base-dev)."""
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class SmokeTests(unittest.TestCase):
    def test_dayofile(self):
        data = json.loads((ROOT / "dayo.json").read_text())
        self.assertTrue(data["app_id"])
        self.assertEqual(data["runtime"].get("cpp_qt6"), True)

    def test_sources_present(self):
        self.assertTrue((ROOT / "src" / "main.cpp").is_file())
        self.assertTrue((ROOT / "CMakeLists.txt").is_file())


if __name__ == "__main__":
    unittest.main()
