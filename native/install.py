"""Install native DLL and configure portable or local Chinese symbol manifests."""
import argparse
import json
import os
from pathlib import Path
import shutil
import sys
import xml.etree.ElementTree as ET


def collect(manifests, destination):
    rows = []
    previews = destination / "previews"
    previews.mkdir(parents=True, exist_ok=True)
    ET.register_namespace("", "http://www.w3.org/2000/svg")
    for manifest in manifests:
        data = json.loads(manifest.read_text(encoding="utf-8-sig"))
        symbols = data if isinstance(data, list) else data["symbols"]
        for entry in symbols:
            row = dict(entry)
            file = Path(row["file"])
            if not file.is_absolute(): file = manifest.parent / file
            if not file.is_file(): raise ValueError("图块文件不存在：" + str(file))
            pid = row["block"].startswith("ISO10628")
            preview = Path(row.get("preview", ""))
            if not preview.is_absolute(): preview = manifest.parent / preview
            if not preview.is_file():
                preview = manifest.parent / ("预览" if pid else "源图预览") / ((f'{int(row["id"]):03d}' if pid else str(row["id"])) + ".svg")
            root = ET.fromstring(preview.read_text(encoding="utf-8"))
            view = root.get("viewBox", "0 0 100 100").replace(",", " ").split()
            if len(view) == 4:
                root.insert(0, ET.Element("{http://www.w3.org/2000/svg}rect", dict(zip(["x", "y", "width", "height"], view), fill="#ffffff")))
            preview_file = previews / (("pid_" if pid else "qet_") + str(row["id"]) + ".svg")
            preview_file.write_text(ET.tostring(root, encoding="unicode"), encoding="utf-8")
            category = row["category"]
            if isinstance(category, str): category = [category]
            rows.append({"name": row["name"], "block": row["block"], "file": str(file.resolve()),
                         "preview": str(preview_file), "prefix": row.get("autonumber", {}).get("prefix", row.get("prefix", "Z")),
                         "tag": row.get("autonumber", {}).get("tag", row.get("tag", "OCS_TAG")),
                         "category": ["01 给排水 · P&ID" if pid else "02 电气 · QET"] + category})
    return rows


def main():
    parser = argparse.ArgumentParser(description="安装 OpenCAD 内部树形图库插件")
    parser.add_argument("--library", action="append", type=Path, required=True, help="manifest.json / 元件清单.json")
    parser.add_argument("--dll", type=Path, default=Path(__file__).parent / "opencad_symbol_library.dll")
    args = parser.parse_args()
    if os.name != "nt": raise RuntimeError("此安装包适用于 Windows OpenCAD。")
    if not args.dll.is_file(): raise FileNotFoundError(args.dll)
    destination = Path(os.environ["APPDATA"]) / "OpenCADStudio/plugins/fhqfnyy.symbol_library"
    destination.mkdir(parents=True, exist_ok=True)
    config = destination / "library.json"
    if config.exists(): shutil.copy2(config, config.with_suffix(".json.bak"))
    rows = collect(args.library, destination)
    source = Path(__file__).parent
    package = source / "python/opencad_autotag"
    if not package.is_dir(): package = source.parent / "src/opencad_autotag"
    shutil.copytree(package, destination / "python/opencad_autotag", dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns("__pycache__"))
    for name in ["plugin.toml", "bridge.py"]: shutil.copy2(source / name, destination / name)
    shutil.copy2(args.dll, destination / "opencad_symbol_library.dll")
    config.write_text(json.dumps({"symbols": rows, "python": sys.executable, "bridge": str(destination / "bridge.py")}, ensure_ascii=False), encoding="utf-8")
    print(f"已安装 {len(rows)} 个符号。重开 OpenCAD，在“专业图库”中点击“树形图库”，或执行 OCSL_LIBRARY。")


if __name__ == "__main__": main()
