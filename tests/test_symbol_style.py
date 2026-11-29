from pathlib import Path
import tempfile
import unittest
import ezdxf
from opencad_autotag.symbol_style import normalize_dxf


class SymbolStyleTests(unittest.TestCase):
    def test_black_truecolor_removed_and_input_defaults_preserved(self):
        doc = ezdxf.new()
        doc.layers.new("LABELS", dxfattribs={"color": 4})
        text = doc.modelspace().add_text("ACS", dxfattribs={"layer": "LABELS", "true_color": 0})
        field = doc.modelspace().add_attdef("FIELD_1", (2, 3), text="default", dxfattribs={"flags": 4})
        circle = doc.modelspace().add_circle((9, 8), 3, dxfattribs={"color": 3})
        self.assertEqual(normalize_dxf(doc), 2)
        self.assertEqual(text.dxf.color, 0)
        self.assertEqual(text.dxf.layer, "0")
        self.assertFalse(text.dxf.hasattr("true_color"))
        self.assertEqual(field.dxf.flags, 8)
        self.assertEqual(field.dxf.text, "default")
        self.assertEqual(circle.dxf.color, 3)
        self.assertEqual(tuple(circle.dxf.center), (9, 8, 0))
        self.assertEqual(normalize_dxf(doc), 0)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "symbol.dxf"
            doc.saveas(path)
            loaded = ezdxf.readfile(path)
            self.assertFalse(loaded.modelspace().query("TEXT")[0].dxf.hasattr("true_color"))
            self.assertEqual(loaded.modelspace().query("ATTDEF")[0].dxf.flags, 8)
