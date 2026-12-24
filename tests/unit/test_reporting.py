import json
import unittest

from starlette.applications import Starlette
from starlette.responses import JSONResponse
from starlette.routing import Route
from starlette.testclient import TestClient

from evaluations.reporting import performance
from twiggy.telemetry import RequestLog


class ReportingTests(unittest.TestCase):
    def test_inclusive_percentiles_in_milliseconds(self):
        summary = performance([2, 4], [0.010, 0.110])
        self.assertEqual(summary["mean_tool_calls"], 3)
        self.assertEqual(summary["latency_ms"]["p50"], 60)
        self.assertEqual(summary["latency_ms"]["p95"], 105)

    def test_logs_redact_paths_credentials_and_payloads(self):
        async def handler(request):
            return JSONResponse({"ignored": "private"}, status_code=403)

        app = Starlette(routes=[Route("/api/tools/{tool}", handler, methods=["POST"])])
        records = []
        with TestClient(RequestLog(app, emit=records.append)) as http:
            response = http.post(
                "/api/tools/private?name=private",
                json={"text": "private"},
                headers={"Authorization": "Bearer private"},
            )
        self.assertEqual(len(records), 1)
        self.assertNotIn("private", records[0])
        event = json.loads(records[0])
        self.assertEqual(event["route"], "/api/tools/{tool}")
        self.assertEqual(event["request_id"], response.headers["X-Request-ID"])
        self.assertEqual(event["status"], 403)
        self.assertGreaterEqual(event["duration_ms"], 0)
