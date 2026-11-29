"""OpenCAD's authenticated loopback JSONL transport; no remote endpoints."""
import json
from pathlib import Path
import socket
import uuid


class APIError(RuntimeError):
    pass


class SocketHost:
    def __init__(self, descriptor):
        port = descriptor.get("port")
        token = descriptor.get("token")
        if isinstance(port, bool) or not isinstance(port, int) or not 1 <= port <= 65535:
            raise ValueError("Invalid OpenCAD descriptor port")
        if not isinstance(token, str) or not token:
            raise ValueError("Missing OpenCAD descriptor token")
        self.port = port
        self._token = token

    def post(self, op, parameters=None):
        request = dict(parameters or {})
        request.update(op=op, protocol=1, token=self._token)
        request.setdefault("request_id", uuid.uuid4().hex)
        with socket.create_connection(("127.0.0.1", self.port), timeout=0.8) as connection:
            connection.settimeout(0.8 if op == "state" else 4)
            connection.sendall((json.dumps(request, ensure_ascii=False) + "\n").encode("utf-8"))
            with connection.makefile("r", encoding="utf-8") as stream:
                line = stream.readline(64 * 1024 * 1024 + 1)
            if not line or len(line) > 64 * 1024 * 1024:
                raise APIError("Empty or oversized OpenCAD response")
            response = json.loads(line)
        if response.get("ok") is False:
            # Never echo the request, token, descriptor or entity contents into a log.
            error = response.get("error") or {}
            code = error.get("code") if isinstance(error, dict) else None
            raise APIError(str(code or response.get("code") or "request_rejected"))
        return response


def descriptors(directory):
    for path in Path(directory).glob("*.json"):
        try:
            yield path, SocketHost(json.loads(path.read_text(encoding="utf-8")))
        except (OSError, ValueError, TypeError):
            continue
