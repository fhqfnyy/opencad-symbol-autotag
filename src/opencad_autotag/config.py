"""Portable paths and validated, atomically replaceable rules."""
import json
import os
from pathlib import Path
import re
import tempfile


def default_config():
    root = Path(os.environ.get("LOCALAPPDATA", Path.home() / ".local" / "share"))
    return root / "OpenCADSymbolAutoTag" / "data" / "rules.json"


def load_config(path):
    data = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    if data.get("version") != 1 or not isinstance(data.get("items"), list):
        raise ValueError("Expected version: 1 and items: [...] in the rules file")
    seen = set()
    for rule in data["items"]:
        for key in ("block", "tag", "prefix"):
            if not isinstance(rule.get(key), str) or not rule[key].strip():
                raise ValueError(f"Missing rule field: {key}")
        if not re.fullmatch(r"[A-Z]{1,12}", rule["prefix"]):
            raise ValueError("Prefixes must contain 1-12 uppercase ASCII letters")
        name = rule["block"].casefold()
        if name in seen:
            raise ValueError(f"Duplicate block rule: {rule['block']}")
        seen.add(name)
    interval = data.get("poll_interval", 0.6)
    if isinstance(interval, bool) or not isinstance(interval, (int, float)) or not 0.1 <= interval <= 60:
        raise ValueError("poll_interval must be between 0.1 and 60 seconds")
    excluded = data.get("excluded_roots", [])
    if not isinstance(excluded, list) or any(not isinstance(p, str) or not p for p in excluded):
        raise ValueError("excluded_roots must be a list of nonempty directory paths")
    return data


def save_config(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    # The daemon always sees a complete JSON document, also on Windows.
    fd, temporary = tempfile.mkstemp(prefix=".rules-", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(data, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
        load_config(temporary)
        os.replace(temporary, path)
    finally:
        Path(temporary).unlink(missing_ok=True)
