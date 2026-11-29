import json
from pathlib import Path
import runpy
import tempfile
import unittest

IMPORT_RULES = runpy.run_path(str(Path(__file__).resolve().parents[1] / "libraries" / "import_rules.py"))["import_rules"]


class RulesImportTests(unittest.TestCase):
    def test_merge_idempotent_preserves_user_prefix_and_backs_up(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            package = root / "package"
            package.mkdir()
            (package / "rules.json").write_text(json.dumps({"version": 1, "items": [
                {"block": "MOTOR", "tag": "OCS_TAG", "prefix": "M"},
                {"block": "PUMP", "tag": "OCS_TAG", "prefix": "P"},
            ]}), encoding="utf-8")
            config = root / "config" / "rules.json"
            config.parent.mkdir()
            config.write_text(json.dumps({"version": 1, "items": [
                {"block": "MOTOR", "tag": "OCS_TAG", "prefix": "EM"}
            ]}), encoding="utf-8")
            self.assertEqual(IMPORT_RULES(package, config), 1)
            self.assertEqual(IMPORT_RULES(package, config), 0)
            data = json.loads(config.read_text(encoding="utf-8"))
            self.assertEqual([r["prefix"] for r in data["items"]], ["EM", "P"])
            self.assertEqual(data["excluded_roots"], [str(package.resolve() / "图形库")])
            self.assertEqual(len(list(config.parent.glob("rules.backup-*.json"))), 2)

    def test_invalid_incoming_does_not_modify_existing(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "rules.json").write_text(json.dumps({"version": 1, "items": [
                {"block": "BAD", "tag": "TAG", "prefix": "../x"}
            ]}), encoding="utf-8")
            config = root / "existing.json"
            config.write_text('{"version": 1, "items": []}', encoding="utf-8")
            before = config.read_bytes()
            with self.assertRaises(ValueError):
                IMPORT_RULES(root, config)
            self.assertEqual(config.read_bytes(), before)
