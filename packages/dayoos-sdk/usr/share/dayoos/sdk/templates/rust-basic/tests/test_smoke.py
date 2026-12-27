"""Smoke test for the Rust scaffold: manifest + sources exist.
cargo is absent from the base image (see template README)."""
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class SmokeTests(unittest.TestCase):
    def test_dayofile(self):
        data = json.loads((ROOT / "dayo.json").read_text())
        self.assertTrue(data["app_id"])
        self.assertEqual(data["runtime"].get("rust"), True)

    def test_sources_present(self):
        self.assertTrue((ROOT / "src" / "main.rs").is_file())
        self.assertTrue((ROOT / "Cargo.toml").exists())


if __name__ == "__main__":
    unittest.main()
