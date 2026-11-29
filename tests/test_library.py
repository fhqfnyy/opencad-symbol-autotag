import json
from pathlib import Path
import tempfile
import unittest

import ezdxf
from opencad_autotag.config import load_config, save_config
from opencad_autotag.library import prepare_library


class LibraryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = self.root / "source"
        self.output = self.root / "output"
        self.rules = self.root / "rules.json"
        self.source.mkdir()

    def prototype(self, transformed=False):
        doc = ezdxf.new()
        block = doc.blocks.new("DEMO_MOTOR", base_point=(10, 20) if transformed else (0, 0))
        block.add_circle((10, 20) if transformed else (0, 0), 5)
        doc.modelspace().add_blockref(block.name, (100, 200) if transformed else (0, 0),
                                    dxfattribs={"rotation": 90, "xscale": 2, "yscale": 2} if transformed else {})
        path = self.source / "motor.dxf"
        doc.saveas(path)
        return path

    def test_source_unchanged_output_has_editable_attribute(self):
        path = self.prototype()
        original = path.read_bytes()
        self.assertEqual(prepare_library(self.source, self.output, self.rules), 1)
        self.assertEqual(original, path.read_bytes())
        rule = load_config(self.rules)["items"][0]
        self.assertEqual(rule["prefix"], "M")
        doc = ezdxf.readfile(self.output / (rule["block"] + ".dxf"))
        self.assertIsNotNone(doc.modelspace().query("ATTDEF").first)
        self.assertEqual(doc.modelspace().query("ATTDEF")[0].dxf.text, "")
        self.assertFalse(list(doc.modelspace().query("INSERT")))
        self.assertNotIn(rule["block"], doc.blocks)

    def test_nonzero_base_rotation_scale_transform_once(self):
        path = self.prototype(True)
        original = ezdxf.readfile(path)
        original_ref = original.modelspace().query("INSERT")[0]
        prepare_library(self.source, self.output, self.rules)
        doc = ezdxf.readfile(self.output / "DEMO_MOTOR.dxf")
        # Source geometry and inserted ATTDEF must undergo the prototype transform exactly once.
        expected_center = original_ref.matrix44().transform((10, 20, 0))
        self.assertTrue(doc.modelspace().query("CIRCLE")[0].dxf.center.isclose(expected_center))
        definition = doc.modelspace().query("ATTDEF")[0]
        self.assertTrue(definition.dxf.insert.isclose((93, 213, 0), abs_tol=1e-6))

    def test_nested_or_existing_output_refused(self):
        self.prototype()
        with self.assertRaises(ValueError):
            prepare_library(self.source, self.source / "nested", self.rules)
        self.output.mkdir()
        (self.output / "keep.txt").write_text("keep")
        with self.assertRaises(ValueError):
            prepare_library(self.source, self.output, self.rules)

    def test_multi_symbol_sheet_refused(self):
        path = self.prototype()
        doc = ezdxf.readfile(path)
        doc.modelspace().add_blockref("DEMO_MOTOR", (50, 0))
        doc.saveas(path)
        with self.assertRaises(ValueError):
            prepare_library(self.source, self.output, self.rules)

    def test_raw_geometry_wrapped_without_displacement(self):
        doc = ezdxf.new()
        doc.modelspace().add_circle((12, 34), 6)
        doc.saveas(self.source / "pump.dxf")
        prepare_library(self.source, self.output, self.rules)
        result = ezdxf.readfile(self.output / "pump.dxf")
        self.assertTrue(result.modelspace().query("CIRCLE")[0].dxf.center.isclose((12, 34, 0)))

    def test_config_rejects_duplicate_or_invalid_prefix(self):
        rule = {"block": "TEST", "tag": "OCS_TAG", "prefix": "M"}
        for items in [[rule, rule], [{**rule, "prefix": "../M"}]]:
            with self.assertRaises(ValueError):
                save_config(self.rules, {"version": 1, "items": items})
        self.assertFalse(self.rules.exists())


if __name__ == "__main__":
    unittest.main()
