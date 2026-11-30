"""Per-user background observer, single instance per configuration."""
import json
import logging
from logging.handlers import RotatingFileHandler
import os
from pathlib import Path
import time

from .config import load_config
from .engine import Numberer
from .transport import descriptors


def run(config_path):
    if os.name != "nt":
        raise RuntimeError("The background observer currently supports Windows only")
    import msvcrt

    config_path = Path(config_path).resolve()
    data = load_config(config_path)
    directory = config_path.parent
    with (directory / "service.lock").open("a+b") as lock:
        lock.seek(0)
        lock.write(b"0")
        lock.flush()
        lock.seek(0)
        try:
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            return
        logger = logging.getLogger("opencad_autotag")
        logger.setLevel(logging.INFO)
        handler = RotatingFileHandler(directory / "service.log", maxBytes=1048576, backupCount=2, encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(asctime)s %(message)s"))
        logger.addHandler(handler)
        pid_path = directory / "service.pid.json"
        pid_path.write_text(json.dumps({"pid": os.getpid(), "config": str(config_path)}), encoding="utf-8")
        retry_after = {}
        engine = Numberer(data["items"], data.get("excluded_roots", []))
        config_mtime = config_path.stat().st_mtime_ns
        descriptor_directory = Path(os.environ["APPDATA"]) / "OpenCADStudio" / "automation"
        logger.info("Observer started")
        try:
            while True:
                try:
                    if config_path.stat().st_mtime_ns != config_mtime:
                        candidate = load_config(config_path)
                        engine.rules = {r["block"].casefold(): r for r in candidate["items"]}
                        engine.excluded_roots = [Path(p).resolve() for p in candidate.get("excluded_roots", [])]
                        data = candidate
                        config_mtime = config_path.stat().st_mtime_ns
                    if not (directory / "paused.flag").exists():
                        for path, host in descriptors(descriptor_directory):
                            if time.monotonic() < retry_after.get(path, 0):
                                continue
                            try:
                                # Observers need document/command metadata, not
                                # the gallery's full SVG/control snapshot.
                                state = host.post("state", {"compact": True})
                                if state.get("mode") != "gui" or not state.get("enabled"):
                                    continue
                                changes = engine.scan(host, state)
                                if changes:
                                    # Logs contain counts only, not drawing paths, names, handles or identifiers.
                                    logger.info("Assigned %d identifier(s)", len(changes))
                            except Exception as error:
                                retry_after[path] = time.monotonic() + 30
                                logger.warning("Session postponed: %s", type(error).__name__)
                except Exception as error:
                    logger.warning("Observer retry: %s", type(error).__name__)
                time.sleep(data.get("poll_interval", 0.6))
        finally:
            pid_path.unlink(missing_ok=True)
            handler.close()
            logger.removeHandler(handler)
