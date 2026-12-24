"""Bound input and request rates for the single-process SQLite service."""

import math
import time
from collections import OrderedDict, deque
from threading import Lock

from starlette.datastructures import MutableHeaders
from starlette.responses import JSONResponse

MAX_BODY = 64 * 1024
LIMITS = {"auth": 20, "guest": 300, "source": 2400, "chat": 90, "account": 600}
PUBLIC = {"/api/login": "auth", "/api/signup": "auth", "/api/eval/token": "guest"}


class RateWindow:
    def __init__(self):
        self.buckets = OrderedDict()
        self.lock = Lock()

    def check(self, category, actor):
        with self.lock:
            now = time.monotonic()
            key = (category, actor)
            calls = self.buckets.setdefault(key, deque())
            self.buckets.move_to_end(key)
            if len(self.buckets) > 8192:
                self.buckets.popitem(last=False)
            while calls and calls[0] <= now - 60:
                calls.popleft()
            if len(calls) >= LIMITS[category]:
                wait = max(1, math.ceil(calls[0] + 60 - now))
                return JSONResponse(
                    {"detail": f"Too many requests. Try again in {wait} seconds."},
                    429,
                    headers={"Retry-After": str(wait)},
                )
            calls.append(now)


class RequestGuard:
    def __init__(self, app, rates):
        self.app = app
        self.rates = rates

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        path = scope["path"]
        api = path.startswith(("/api/", "/mcp"))

        async def secured(message):
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                headers["X-Content-Type-Options"] = "nosniff"
                headers["X-Frame-Options"] = "DENY"
                headers["Referrer-Policy"] = "no-referrer"
                if api:
                    headers["Cache-Control"] = "no-store"
                if scope["scheme"] == "https":
                    headers["Strict-Transport-Security"] = "max-age=31536000"
            await send(message)

        if api:
            peer = (scope.get("client") or ("unknown",))[0]
            rejection = self.rates.check("source", peer)
            if rejection is None and path in PUBLIC:
                rejection = self.rates.check(PUBLIC[path], peer)
            if rejection is not None:
                return await rejection(scope, receive, secured)
        if scope["method"] not in ("POST", "PUT", "PATCH", "DELETE"):
            return await self.app(scope, receive, secured)

        # Count actual bytes, including requests without Content-Length. Never
        # buffer responses: chat, tracking and MCP streaming must stay live.
        body = bytearray()
        while True:
            event = await receive()
            if event["type"] == "http.disconnect":
                return
            data = event.get("body", b"")
            if len(body) + len(data) > MAX_BODY:
                return await JSONResponse({"detail": "Request exceeds 64 KiB."}, 413)(
                    scope, receive, secured
                )
            body.extend(data)
            if not event.get("more_body"):
                break

        pending = True

        async def buffered():
            nonlocal pending
            if pending:
                pending = False
                return {"type": "http.request", "body": bytes(body), "more_body": False}
            return await receive()

        await self.app(scope, buffered, secured)
