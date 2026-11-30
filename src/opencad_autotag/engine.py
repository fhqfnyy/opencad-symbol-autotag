"""Stateful numbering policy, independent of sockets, Windows and DXF libraries."""
from collections import Counter
from pathlib import Path
import re


def drawing_space(entity):
    space = entity.get("space", "").casefold()
    return space == "*model_space" or space.startswith("*paper_space")


def busy(state):
    return any(state.get(key) for key in (
        "command", "modal", "operation", "block_editor", "text_editor", "mtext_editor", "read_only"
    ))


def normalized(value):
    return str(value).strip().lstrip("-").upper()


class Numberer:
    def __init__(self, rules, excluded_roots=()):
        self.rules = {rule["block"].casefold(): rule for rule in rules}
        self.excluded_roots = [Path(path).resolve() for path in excluded_roots]
        self.documents = {}

    @staticmethod
    def query_all(host, document_id, kind, detail):
        result = []
        offset = 0
        while True:
            response = host.post("query", {
                "document_id": document_id, "type": kind,
                "detail": detail, "limit": 10000, "offset": offset,
            })
            entities = response.get("entities", [])
            result.extend(entities)
            if len(entities) < 10000:
                return result
            offset += len(entities)

    def scan(self, host, state):
        if busy(state):
            return []
        document_id = state["document_id"]
        document = next((doc for doc in state.get("documents", []) if doc["id"] == document_id), {})
        if document.get("start"):
            return []
        path = document.get("path")
        if path and any(Path(path).resolve().is_relative_to(root) for root in self.excluded_roots):
            return []
        key = (state.get("session_id", "default"), document_id)
        cache = self.documents.setdefault(key, {"seen": set(), "maximum": {}, "revision": None})
        revision = state.get("revision")
        if revision == cache["revision"]:
            return []
        references = [e for e in self.query_all(host, document_id, "Insert", "full") if drawing_space(e)]
        texts = [e for e in self.query_all(host, document_id, "Text", "geometry") if drawing_space(e)]
        used = set()
        occurrences = Counter()
        for entity in references:
            values = [a.get("value", "") for a in entity.get("properties", {}).get("attributes", [])]
            # Count once per reference, even if two attributes show the same code.
            occurrences.update(set(normalized(value) for value in values if value))
            used.update(normalized(value) for value in values)
        used.update(normalized(e.get("text", e.get("value", ""))) for e in texts)
        for value in used:
            match = re.fullmatch(r"([A-Z]+)([0-9]+)", value)
            if match:
                prefix, number = match.groups()
                cache["maximum"][prefix] = max(cache["maximum"].get(prefix, 0), int(number))
        current = host.post("state", {"compact": True})
        if current.get("document_id") != document_id or current.get("revision") != revision or busy(current):
            return []  # The user changed the drawing while it was being read.
        if not cache.get("initialized"):
            cache["seen"].update(e["handle"] for e in references)
            cache.update(initialized=True, revision=revision)
            return []  # Attach is read-only: existing drawings are never retroactively renumbered.
        changes = []
        expected_revision = revision
        for entity in sorted(references, key=lambda e: int(e["handle"], 16)):
            handle = entity["handle"]
            rule = self.rules.get(entity.get("block", "").casefold())
            if not rule or handle in cache["seen"]:
                continue
            attributes = entity.get("properties", {}).get("attributes", [])
            found = next(((i, a) for i, a in enumerate(attributes)
                          if a.get("tag", "").casefold() == rule["tag"].casefold()), None)
            if found is None:
                continue
            index, attribute = found
            previous = attribute.get("value", "")
            # A unique manually supplied identifier is respected. Only blank/new duplicates change.
            if str(previous).strip() and occurrences[normalized(previous)] < 2:
                continue
            prefix = rule["prefix"]
            number = cache["maximum"].get(prefix, 0) + 1
            while f"{prefix}{number}" in used:
                number += 1
            code = f"{prefix}{number}"
            current = host.post("state", {"compact": True})
            if current.get("document_id") != document_id or current.get("revision") != expected_revision or busy(current):
                return changes
            response = host.post("set_properties", {
                "document_id": document_id, "revision": expected_revision,
                "collection": "entities", "handle": handle,
                "updates": [{"path": f"/attributes/{index}/value", "expected": previous, "value": code}],
            })
            expected_revision = response.get("state", {}).get("revision")
            if expected_revision is None:
                expected_revision = host.post("state", {"compact": True})["revision"]
            if previous:
                occurrences[normalized(previous)] -= 1
            attribute["value"] = code
            occurrences[code] += 1
            used.add(code)
            cache["maximum"][prefix] = number
            cache["seen"].add(handle)
            changes.append({"handle": handle, "code": code})
        cache["seen"].update(e["handle"] for e in references)
        cache["revision"] = expected_revision
        return changes
