"""Insertable symbol text follows its reference color; attributes use defaults."""


def normalize_dxf(document):
    changed = 0
    for entity in document.entitydb.values():
        if not entity.is_alive or entity.dxftype() not in {"TEXT", "MTEXT", "ATTDEF", "ATTRIB"}:
            continue
        dirty = entity.dxf.color != 0 or entity.dxf.layer != "0"
        entity.dxf.color = 0  # ByBlock -> reference -> its layer/color.
        entity.dxf.layer = "0"
        for key in ("true_color", "color_name"):
            if entity.dxf.hasattr(key):
                entity.dxf.discard(key)
                dirty = True
        if entity.dxftype() == "ATTDEF":
            flags = (entity.dxf.flags | 8) & ~4  # preset; do not verify on insertion.
            dirty |= flags != entity.dxf.flags
            entity.dxf.flags = flags
        changed += int(dirty)
    return changed
