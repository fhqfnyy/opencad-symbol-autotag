"""Prepare copies of single-symbol DXFs; never overwrite the input library."""
from pathlib import Path
import re

from .config import save_config


PREFIX_KEYWORDS = [
    ("FR", ("热继电器", "过载继电器", "thermal relay")),
    ("KT", ("时间继电器", "延时线圈", "延时继电器", "timer relay")),
    ("KM", ("接触器", "contactor")),
    ("QF", ("断路器", "circuit breaker")),
    ("QS", ("隔离开关", "disconnector")),
    ("FU", ("熔断器", "保险丝", "fuse")),
    ("SB", ("按钮", "pushbutton", "push button")),
    ("HL", ("指示灯", "信号灯", "indicator lamp")),
    ("PV", ("电压表", "voltmeter")), ("PA", ("电流表", "ammeter")),
    ("T", ("变压器", "transformer")), ("G", ("发电机", "generator")),
    ("M", ("电动机", "电机", "马达", "motor")),
    ("KA", ("继电器", "relay")), ("P", ("泵", "pump")),
    ("V", ("阀", "valve")), ("TK", ("储罐", "tank", "vessel")),
    ("X", ("端子", "连接器", "terminal", "connector")),
    ("SA", ("开关", "switch")), ("R", ("电阻", "resistor")),
    ("C", ("电容", "capacitor")), ("L", ("电感", "inductor")),
    ("VD", ("二极管", "diode")), ("VT", ("三极管", "transistor")),
    ("B", ("传感器", "sensor")), ("U", ("电源", "power supply")),
]


def infer_prefix(name):
    name = name.casefold()
    for prefix, words in PREFIX_KEYWORDS:
        if any(word in name for word in words):
            return prefix
    return "Z"


def prepare_library(source, output, rules_path):
    import ezdxf
    from ezdxf import bbox

    source = Path(source).resolve(strict=True)
    output = Path(output).resolve()
    if not source.is_dir():
        raise ValueError("Input must be a directory of single-symbol DXF files")
    if source == output or output.is_relative_to(source) or source.is_relative_to(output):
        raise ValueError("Input/output libraries must be separate, non-nested directories")
    if output.exists() and any(output.iterdir()):
        raise ValueError("Output directory must be new or empty")
    files = sorted(p for p in source.rglob("*") if p.suffix.casefold() == ".dxf" and p.is_file())
    if not files:
        raise ValueError("No DXF files found")
    # Preflight everything before creating output. Sheets with multiple symbols need explicit splitting.
    seen = set()
    for path in files:
        if not path.resolve().is_relative_to(source):
            raise ValueError("Symbolic links outside the input library are unsupported")
        doc = ezdxf.readfile(path)
        refs = list(doc.modelspace().query("INSERT"))
        if len(refs) > 1 or (refs and len(doc.modelspace()) != 1):
            raise ValueError(f"Expected one symbol per file: {path.name}")
        name = refs[0].dxf.name if refs else path.stem
        if name.casefold() in seen:
            raise ValueError(f"Duplicate block name; rename/split before preparation: {name}")
        if refs and (refs[0].dxf.row_count != 1 or refs[0].dxf.column_count != 1):
            raise ValueError("MINSERT arrays are unsupported in source symbol files")
        seen.add(name.casefold())
    output.mkdir(parents=True, exist_ok=True)
    items = []
    for path in files:
        doc = ezdxf.readfile(path)
        refs = list(doc.modelspace().query("INSERT"))
        if refs:
            reference = refs[0]
            block = doc.blocks[reference.dxf.name]
        else:
            if not len(doc.modelspace()):
                raise ValueError(f"Empty symbol: {path.name}")
            block = doc.blocks.new(path.stem)
            for entity in list(doc.modelspace()):
                doc.modelspace().unlink_entity(entity)
                block.add_entity(entity)
            reference = doc.modelspace().add_blockref(block.name, block.block.dxf.base_point)
        tag = "OCS_TAG"
        definition = block.get_attdef(tag)
        if definition is not None and (definition.is_const or definition.dxf.text.strip()):
            raise ValueError(f"OCS_TAG already has a constant/manual value: {path.name}")
        if definition is None:
            labels = [a for a in block.query("ATTDEF")
                      if a.dxf.tag.startswith("LABEL_") and not a.dxf.text.strip() and not a.is_const]
            if labels:
                definition = labels[0]
                tag = definition.dxf.tag
            else:
                extents = bbox.extents(block)
                if not extents.has_data:
                    raise ValueError(f"Symbol has no drawable geometry: {path.name}")
                height = max(1.5, min(2.5, max(extents.size.x, extents.size.y) * 0.12))
                definition = block.add_attdef(tag, (extents.extmax.x + height, extents.extmax.y - height),
                                             text="", height=height, dxfattribs={"flags": 8})
        if "OCS_AUTOTAG_TEXT" not in doc.styles:
            doc.styles.new("OCS_AUTOTAG_TEXT", dxfattribs={"font": "times.ttf"})
        definition.dxf.style = "OCS_AUTOTAG_TEXT"
        definition.dxf.flags = (definition.dxf.flags | 8) & ~1
        definition.dxf.prompt = "Automatic identifier"
        attribute = reference.get_attrib(tag)
        if attribute is None:
            # ATTDEF is in block coordinates. The prototype INSERT can be rotated/scaled/translated.
            attribute = reference.add_attrib(tag, "", definition.dxf.insert,
                                            dxfattribs={"height": definition.dxf.height,
                                                        "style": "OCS_AUTOTAG_TEXT", "flags": 8})
            attribute.transform(reference.matrix44())
        else:
            attribute.dxf.style = "OCS_AUTOTAG_TEXT"
            attribute.dxf.flags = (attribute.dxf.flags | 8) & ~1
        # OpenCAD Libraries imports a file's MODEL SPACE as a block named after the file.
        # A same-named nested block causes "Block already exists" on the first click;
        # a differently named nested INSERT hides the identifier inside a wrapper.
        # Export direct geometry + ATTDEF, with the filename equal to the canonical rule name.
        canonical_name = block.name
        matrix = reference.matrix44()
        if reference.get_attrib(tag).dxf.text.strip():
            raise ValueError(f"Prototype already has a manual identifier: {path.name}")
        doc.modelspace().delete_entity(reference)
        for entity in list(block):
            block.unlink_entity(entity)
            doc.modelspace().add_entity(entity)
            entity.transform(matrix)
        doc.blocks.delete_block(canonical_name, safe=True)
        destination = output / path.relative_to(source).with_name(canonical_name + ".dxf")
        destination.parent.mkdir(parents=True, exist_ok=True)
        from .symbol_style import normalize_dxf
        normalize_dxf(doc)
        doc.saveas(destination)
        reloaded = ezdxf.readfile(destination)
        if reloaded.audit().has_errors:
            raise ValueError(f"DXF audit failed: {path.name}")
        items.append({"name": path.stem, "block": canonical_name, "tag": tag,
                      "prefix": infer_prefix(path.stem + " " + canonical_name)})
    # Exclude both source and output symbol prototypes from the observer.
    save_config(rules_path, {"version": 1, "poll_interval": 0.6,
                            "excluded_roots": [str(source), str(output)], "items": items})
    return len(items)
