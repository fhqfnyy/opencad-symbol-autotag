"""Windowless import helpers for the native OpenCAD symbol panel."""
import json
import os
import time
from pathlib import Path
from .transport import SocketHost


def begin_insert(host, target, row):
    """Use the real native INSERT preview with preset unit scale and zero angle."""
    handles = insert_symbol(host, target, row, [0, 0, 0])
    host.post("entities_delete", {"document_id": target, "handles": handles})
    host.post("start", {"document_id": target, "cmd": "-INSERT"})
    for value in (row["block"], "S", "1", "R", "0"):
        host.post("input", {"document_id": target, "kind": "token", "text": value})
    state = host.post("state")
    command = state.get("command") or {}
    if command.get("name") != "-INSERT" or "point" not in command.get("accepts", []):
        raise RuntimeError("未能进入 OpenCAD 原生插入状态。")

def connect_host(pid):
    folder = Path(os.environ.get("APPDATA", "")) / "OpenCADStudio" / "automation"
    for path in folder.glob("*.json"):
        try:
            descriptor = json.loads(path.read_text(encoding="utf-8"))
            if descriptor.get("pid") != pid:
                continue
            host = SocketHost(descriptor)
            state = host.post("state")
            if state.get("mode") == "gui":
                return host, state
        except (OSError, ValueError, RuntimeError):
            continue
    raise RuntimeError("未找到此 OpenCAD 窗口的自动化接口，请在设置中启用自动化接口。")


def insert_symbol(host, target, row, point):
    """Import flat modelspace through a temporary document; preserve the source file."""
    source = None
    guard = []
    existing = {doc["id"] for doc in host.post("state").get("documents", [])}
    try:
        if any(doc.get("path") and Path(doc["path"]).resolve() == Path(row["file"]).resolve() for doc in host.post("state").get("documents", [])):
            raise RuntimeError("该图库源文件已经打开，请先关闭源文件标签后再插入。")
        # OpenCAD reuses an empty tab when opening a file. Reserve the
        # target until the temporary document exists, including a new drawing.
        guard = host.post("entities_create", {"document_id":target,"entities":[{"type":"Point","location":[0,0,0]}]})["result"]["handles"]
        host.post("open", {"path": row["file"]})
        state = wait_state(host, lambda s: s.get("document_id") not in existing)
        source = state["document_id"]
        if source in existing:
            source = None
            host.post("activate", {"document_id": target})
            raise RuntimeError("该图库源文件已经打开，请先关闭源文件标签后再插入。")
        if source == target:
            raise RuntimeError("请在工作图纸中插入，不要将图库源文件作为目标图纸。")
        entities = host.post("query", {"document_id": source, "detail": "summary", "limit": 10000})["entities"]
        handles = [e["handle"] for e in entities if e.get("space") == "*Model_Space"]
        defined = host.post("block_define", {"document_id": source, "name": row["block"], "base": [0, 0, 0], "handles": handles})
        # Keep the temporary transport reference out of global auto-numbering.
        # Its block definition still has a blank ATTDEF for the real insertion.
        prototypes = host.post("query", {"document_id": source, "type": "Insert", "detail": "full"})["entities"]
        prototype = next(e for e in prototypes if e["handle"] == defined["result"]["insert"])
        for index, attribute in enumerate(prototype.get("properties", {}).get("attributes", [])):
            if attribute.get("tag", "").casefold() == row.get("tag", "OCS_TAG").casefold():
                host.post("set_properties", {"document_id": source, "revision": host.post("state")["revision"],
                          "collection": "entities", "handle": prototype["handle"],
                          "updates": [{"path": f"/attributes/{index}/value", "expected": attribute.get("value", ""), "value": "OCSL_TEMP"}]})
                break
        copied = host.post("entities_copy_to", {"document_id": target, "handles": [defined["result"]["insert"]]})
        host.post("activate", {"document_id": target})
        wait_state(host, lambda s: s.get("document_id") == target)
        if any(point):
            host.post("entities_transform", {"document_id": target, "handles": copied["result"]["created"], "action": "move", "vector": point})
        return copied["result"]["created"]
    finally:
        if source is not None and source != target:
            host.post("activate", {"document_id": source})
            wait_state(host, lambda s: s.get("document_id") == source)
            host.post("close", {"document_id": source, "discard": True})
            wait_state(host, lambda s: source not in {d["id"] for d in s.get("documents", [])})
            host.post("activate", {"document_id": target})
            wait_state(host, lambda s: s.get("document_id") == target)
        if guard:
            host.post("entities_delete", {"document_id": target, "handles": guard})


def wait_state(host, predicate):
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        state = host.post("state")
        if predicate(state): return state
        time.sleep(0.06)
    raise RuntimeError("OpenCAD 响应超时，请检查图纸是否已打开。")


