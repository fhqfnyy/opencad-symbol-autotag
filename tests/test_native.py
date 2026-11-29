"""Optional real-engine regression. Set OPENCAD_EXE to the installed executable."""
import json
import os
from pathlib import Path
import secrets
import socket
import subprocess
import tempfile
import time
import unittest
from urllib.error import URLError
from urllib.request import Request, urlopen

import ezdxf
from opencad_autotag.engine import Numberer


class NativeHost:
    def __init__(self, executable, directory):
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        self.base = f"http://127.0.0.1:{port}/api/v1/"
        token = secrets.token_urlsafe(32)
        self.headers = {"Authorization": "Bearer " + token, "Content-Type": "application/json"}
        environment = dict(os.environ, OCS_API_TOKEN=token)
        self.log = (directory / "engine.log").open("w", encoding="utf-8")
        options = {"creationflags": subprocess.CREATE_NO_WINDOW} if os.name == "nt" else {}
        self.process = subprocess.Popen([executable, "--http", str(port)], env=environment,
                                        stdout=self.log, stderr=self.log, **options)
        for _ in range(100):
            try:
                self.post("state")
                return
            except (OSError, URLError):
                time.sleep(0.1)
        self.close()
        raise RuntimeError("OpenCAD headless host did not become ready")

    def post(self, op, parameters=None):
        request = Request(self.base + op, data=json.dumps(parameters or {}).encode("utf-8"), headers=self.headers)
        with urlopen(request, timeout=20) as response:
            data = json.load(response)
        if data.get("ok") is False:
            raise RuntimeError("OpenCAD native operation rejected: " + op)
        return data

    def close(self):
        self.process.terminate()
        try:
            self.process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait(timeout=10)
        self.log.close()


@unittest.skipUnless(os.environ.get("OPENCAD_EXE"), "Set OPENCAD_EXE for real-engine integration")
class NativeIntegrationTests(unittest.TestCase):
    def test_prepared_file_import_has_no_name_collision_and_exposes_tag(self):
        from opencad_autotag.library import prepare_library
        from opencad_autotag.config import load_config

        with tempfile.TemporaryDirectory() as folder:
            directory = Path(folder)
            source, output = directory / "source", directory / "output"
            source.mkdir()
            doc = ezdxf.new("R2010")
            block = doc.blocks.new("DEMO_PUMP")
            block.add_circle((0, 0), 5)
            doc.modelspace().add_blockref(block.name, (0, 0))
            doc.saveas(source / "pump.dxf")
            rules_path = directory / "rules.json"
            prepare_library(source, output, rules_path)
            rule = load_config(rules_path)["items"][0]
            host = NativeHost(os.environ["OPENCAD_EXE"], directory)
            try:
                did = host.post("open", {"path": str(output / (rule["block"] + ".dxf"))})["state"]["document_id"]
                numberer = Numberer([rule])
                numberer.scan(host, host.post("state"))
                entities = host.post("query", {"document_id": did, "detail": "summary"})["entities"]
                handles = [e["handle"] for e in entities if e.get("space") == "*Model_Space"]
                # Mirrors the palette's model-space-as-block import, rather than bypassing it.
                host.post("block_define", {"document_id": did, "name": rule["block"],
                                           "base": [0, 0, 0], "handles": handles})
                changes = numberer.scan(host, host.post("state"))
                self.assertEqual([r["code"] for r in changes], ["P1"])
                refs = host.post("query", {"document_id": did, "type": "Insert", "detail": "full"})["entities"]
                self.assertEqual(refs[0]["attributes"]["OCS_TAG"], "P1")
            finally:
                host.close()

    def test_insertion_copy_manual_restart_and_dwg_roundtrip(self):
        with tempfile.TemporaryDirectory() as folder:
            directory = Path(folder)
            drawing = ezdxf.new("R2010")
            drawing.styles.new("TAG_TEXT", dxfattribs={"font": "times.ttf"})
            rules = []
            for name, prefix in [("DEMO_MOTOR", "M"), ("DEMO_PUMP", "P")]:
                block = drawing.blocks.new(name)
                block.add_circle((0, 0), 5)
                block.add_attdef("OCS_TAG", (7, 0), text="", height=2.5,
                                 dxfattribs={"flags": 8, "style": "TAG_TEXT"})
                rules.append({"block": name, "tag": "OCS_TAG", "prefix": prefix})
            path = directory / "fixture.dxf"
            drawing.saveas(path)
            host = NativeHost(os.environ["OPENCAD_EXE"], directory)
            try:
                document_id = host.post("open", {"path": str(path)})["state"]["document_id"]
                engine = Numberer(rules)
                engine.scan(host, host.post("state"))
                host.post("entities_create", {"document_id": document_id, "entities": [
                    {"type": "Insert", "block": "DEMO_MOTOR", "position": [0, 0]},
                    {"type": "Insert", "block": "DEMO_MOTOR", "position": [30, 0], "rotation_deg": 90, "scale": 2},
                    {"type": "Insert", "block": "DEMO_PUMP", "position": [60, 0]},
                ]})
                self.assertEqual([r["code"] for r in engine.scan(host, host.post("state"))], ["M1", "M2", "P1"])
                references = host.post("query", {"document_id": document_id, "type": "Insert", "detail": "full"})["entities"]
                host.post("entities_transform", {"document_id": document_id, "handles": [references[0]["handle"]],
                                                  "action": "copy", "vector": [0, 30]})
                self.assertEqual(engine.scan(host, host.post("state"))[0]["code"], "M3")
                host.post("set_properties", {"document_id": document_id, "collection": "entities", "handle": references[1]["handle"],
                                               "updates": [{"path": "/attributes/0/value", "value": "M20"}]})
                engine.scan(host, host.post("state"))
                saved = directory / "roundtrip.dwg"
                result = host.post("save_verified", {"document_id": document_id, "path": str(saved),
                                                       "target_format": "dwg", "target_version": "2018", "overwrite": True})
                self.assertTrue(result["result"]["verified"])
                host.post("close", {"document_id": document_id, "discard": True})
                document_id = host.post("open", {"path": str(saved)})["state"]["document_id"]
                engine = Numberer(rules)
                engine.scan(host, host.post("state"))
                host.post("entities_create", {"document_id": document_id, "entities": [
                    {"type": "Insert", "block": "DEMO_MOTOR", "position": [90, 0]}]})
                self.assertEqual(engine.scan(host, host.post("state"))[0]["code"], "M21")
            finally:
                host.close()
