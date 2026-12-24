"""Optional JSON request metrics. Do not retain request bodies or raw URLs."""

import json
import time
from uuid import uuid4

from starlette.datastructures import MutableHeaders

from . import __version__


class RequestLog:
    def __init__(self, app, emit=print):
        self.app = app
        self.emit = emit

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        key = uuid4().hex
        start = time.perf_counter()
        status = 500
        complete = False

        async def measured(message):
            nonlocal status, complete
            if message["type"] == "http.response.start":
                status = message["status"]
                MutableHeaders(scope=message)["X-Request-ID"] = key
            await send(message)
            if message["type"] == "http.response.body" and not message.get("more_body"):
                complete = True

        try:
            await self.app(scope, receive, measured)
        finally:
            route = getattr(scope.get("route"), "path", None)
            if scope["path"] == "/mcp":
                route = "/mcp"
            self.emit(
                json.dumps(
                    {
                        "event": "http_request",
                        "request_id": key,
                        "release": __version__,
                        "route": route or "unmatched",
                        "status": status,
                        "complete": complete,
                        "duration_ms": round(1000 * (time.perf_counter() - start), 2),
                    }
                )
            )
