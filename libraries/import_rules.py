"""Merge a downloaded library's portable rules without replacing user prefixes."""
import argparse
import datetime
import json
import os
from pathlib import Path
import re
import shutil
import tempfile


def import_rules(package, config):
    package, config = Path(package).resolve(), Path(config).resolve()
    incoming = json.loads((package / "rules.json").read_text(encoding="utf-8-sig"))
    if incoming.get("version") != 1:
        raise ValueError("Unsupported package rules version")
    for row in incoming["items"]:
        if not all(isinstance(row.get(k), str) and row[k] for k in ("block", "tag", "prefix")):
            raise ValueError("Incomplete rule")
        if not re.fullmatch("[A-Z]{1,12}", row["prefix"]):
            raise ValueError("Invalid prefix")
    if config.exists():
        data = json.loads(config.read_text(encoding="utf-8-sig"))
        if data.get("version") != 1 or not isinstance(data.get("items"), list):
            raise ValueError("Unsupported existing configuration")
    else:
        data = {"version": 1, "items": [], "excluded_roots": [], "poll_interval": 0.6}
    seen = {r["block"].casefold() for r in data["items"]}
    added = 0
    for row in incoming["items"]:
        if row["block"].casefold() not in seen:
            data["items"].append(row)
            seen.add(row["block"].casefold())
            added += 1
    excluded = data.setdefault("excluded_roots", [])
    library = str(package / "图形库")
    if library not in excluded:
        excluded.append(library)
    config.parent.mkdir(parents=True, exist_ok=True)
    if config.exists():
        stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        shutil.copy2(config, config.with_name("rules.backup-" + stamp + ".json"))
    fd, temporary = tempfile.mkstemp(prefix=".rules-import-", suffix=".tmp", dir=config.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(data, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
        os.replace(temporary, config)
    finally:
        Path(temporary).unlink(missing_ok=True)
    return added


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package", type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument("--config", type=Path, default=Path(os.environ.get("LOCALAPPDATA", Path.home() / ".local" / "share")) / "OpenCADSymbolAutoTag" / "data" / "rules.json")
    args = parser.parse_args()
    print("Imported new symbol rules:", import_rules(args.package, args.config))


if __name__ == "__main__":
    main()
