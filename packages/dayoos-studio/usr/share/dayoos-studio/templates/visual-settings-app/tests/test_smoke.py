"""Smoke test — runs headless: skips GUI parts without PyQt6."""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class TestTemplate(unittest.TestCase):
    def test_project_shape(self):
        import json
        data = json.loads((ROOT / "dayo.json").read_text())
        self.assertTrue(data["app_id"])
        self.assertTrue((ROOT / data["entry_point"]).is_file())
        self.assertTrue((ROOT / "design.json").is_file())

    def test_generated_ui_compiles(self):
        for path in (ROOT / "src").glob("ui_*.py"):
            compile(path.read_text(), str(path), "exec")
        compile((ROOT / "src/main.py").read_text(),
                "main.py", "exec")


if __name__ == "__main__":
    unittest.main()
