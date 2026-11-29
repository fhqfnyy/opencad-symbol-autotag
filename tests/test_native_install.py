import importlib.util
import json
from pathlib import Path
import tempfile
import unittest


class NativeInstallTests(unittest.TestCase):
    def test_portable_manifest_resolves_paths_without_changing_source(self):
        module_path = Path(__file__).resolve().parents[1] / "native/install.py"
        spec = importlib.util.spec_from_file_location("native_install", module_path)
        installer = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(installer)
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "pump.dxf").write_text("fixture")
            source = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="-5 -5 10 10"><circle r="3"/></svg>'
            (root / "pump.svg").write_text(source)
            manifest = root / "manifest.json"
            manifest.write_text(json.dumps({"symbols": [{"id": 1, "name": "泵", "block": "ISO10628_PUMP",
                "file": "pump.dxf", "preview": "pump.svg", "category": "液体泵", "autonumber": {"prefix": "P", "tag": "LABEL_9"}}]}), encoding="utf-8")
            rows = installer.collect([manifest], root / "installed")
            self.assertEqual(rows[0]["file"], str((root / "pump.dxf").resolve()))
            self.assertEqual(rows[0]["prefix"], "P")
            self.assertEqual(rows[0]["tag"], "LABEL_9")
            self.assertEqual(rows[0]["category"], ["01 给排水 · P&ID", "液体泵"])
            self.assertIn('fill="#ffffff"', Path(rows[0]["preview"]).read_text())
            self.assertEqual((root / "pump.svg").read_text(), source)
