import copy
import unittest

from opencad_autotag.engine import Numberer


def entity(handle, value="", block="MOTOR", space="*Model_Space"):
    return {"handle": handle, "block": block, "space": space,
            "properties": {"attributes": [{"tag": "OCS_TAG", "value": value}]}}


class FakeHost:
    def __init__(self):
        self.document_id = 1
        self.revision = 0
        self.entities = []
        self.texts = []
        self.writes = []
        self.state_requests = []
        self.extra_state = {}
        self.change_on_query = False

    def state(self):
        return {"session_id": "test", "document_id": self.document_id,
                "documents": [{"id": self.document_id, "start": False}],
                "revision": self.revision, **self.extra_state}

    def post(self, op, parameters=None):
        p = parameters or {}
        if op == "state":
            self.state_requests.append(dict(p))
            return self.state()
        if op == "query":
            if self.change_on_query:
                self.revision += 1
            return {"entities": copy.deepcopy(self.entities if p["type"] == "Insert" else self.texts)}
        if op == "set_properties":
            assert p["revision"] == self.revision
            update = p["updates"][0]
            target = next(e for e in self.entities if e["handle"] == p["handle"])
            index = int(update["path"].split("/")[2])
            assert target["properties"]["attributes"][index]["value"] == update["expected"]
            target["properties"]["attributes"][index]["value"] = update["value"]
            self.writes.append(update["value"])
            self.revision += 1
            return {"state": {"revision": self.revision}}
        raise AssertionError(op)

    def add(self, *entities):
        self.entities.extend(entities)
        self.revision += 1


class NumberingTests(unittest.TestCase):
    def setUp(self):
        self.host = FakeHost()
        self.rules = [{"block": "MOTOR", "tag": "OCS_TAG", "prefix": "M"},
                      {"block": "PUMP", "tag": "OCS_TAG", "prefix": "P"}]
        self.engine = Numberer(self.rules)
        self.scan()

    def scan(self):
        return self.engine.scan(self.host, self.host.state())

    def test_continuous_independent_prefixes(self):
        self.host.add(entity("10"), entity("11"), entity("12", block="PUMP"))
        self.scan()
        self.assertEqual(self.host.writes, ["M1", "M2", "P1"])

    def test_write_guard_requests_metadata_only_state(self):
        self.host.add(entity("10"))
        self.scan()
        self.assertEqual(self.host.writes, ["M1"])
        self.assertTrue(self.host.state_requests)
        self.assertTrue(all(p == {"compact": True} for p in self.host.state_requests))

    def test_attach_preserves_existing_blank_and_manual_tags(self):
        self.host.add(entity("10"), entity("11", "M7"))
        self.engine = Numberer(self.rules)
        self.assertEqual(self.scan(), [])
        self.host.add(entity("12"))
        self.scan()
        self.assertEqual(self.host.writes, ["M8"])

    def test_copy_keeps_original_and_renumbers_new_handle(self):
        self.host.add(entity("10"))
        self.scan()
        self.host.add(entity("11", "M1"), entity("12", "M1"))
        self.scan()
        self.assertEqual(self.host.writes, ["M1", "M2", "M3"])

    def test_manual_higher_code_and_unique_preassigned_tag(self):
        self.host.add(entity("10", "M20"), entity("11"))
        self.scan()
        self.assertEqual(self.host.writes, ["M21"])

    def test_external_text_reserves_number(self):
        self.host.texts = [{"space": "*Model_Space", "text": "M40"}]
        self.host.add(entity("10"))
        self.scan()
        self.assertEqual(self.host.writes, ["M41"])

    def test_new_drawing_starts_at_one(self):
        self.host.add(entity("10"))
        self.scan()
        self.host.document_id = 2
        self.host.entities = []
        self.host.revision = 0
        self.scan()
        self.host.add(entity("10"))
        self.scan()
        self.assertEqual(self.host.writes, ["M1", "M1"])

    def test_undo_blank_does_not_get_rewritten(self):
        self.host.add(entity("10"))
        self.scan()
        self.host.entities[0]["properties"]["attributes"][0]["value"] = ""
        self.host.revision += 1
        self.assertEqual(self.scan(), [])
        self.assertEqual(self.host.writes, ["M1"])

    def test_busy_and_readonly_are_untouched(self):
        self.host.add(entity("10"))
        for flag in ["command", "modal", "operation", "block_editor", "read_only"]:
            self.host.extra_state = {flag: True}
            self.assertEqual(self.scan(), [])
        self.assertEqual(self.host.writes, [])

    def test_block_definitions_and_unknown_symbols_are_untouched(self):
        self.host.add(entity("10", space="*U1"), entity("11", space="CUSTOM"), entity("12", block="UNKNOWN"))
        self.assertEqual(self.scan(), [])

    def test_changed_snapshot_is_not_written(self):
        self.host.add(entity("10"))
        self.host.change_on_query = True
        self.assertEqual(self.scan(), [])
        self.assertEqual(self.host.writes, [])

    def test_missing_attribute_is_not_created(self):
        row = entity("10")
        row["properties"]["attributes"] = []
        self.host.add(row)
        self.assertEqual(self.scan(), [])

    def test_restarted_service_reserves_saved_numbers(self):
        self.host.add(entity("10", "M12"))
        self.engine = Numberer(self.rules)
        self.scan()
        self.host.add(entity("11"))
        self.scan()
        self.assertEqual(self.host.writes, ["M13"])


if __name__ == "__main__":
    unittest.main()
