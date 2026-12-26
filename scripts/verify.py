"""Check the unpacked application on loopback with a disposable SQLite database."""

import argparse
import json
import logging
import os
import platform
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

import httpx

from evaluations.reporting import save
from twiggy import __version__


def serve():
    import uvicorn

    # Bind before announcing the port. Never connect to somebody else's server.
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        print(sock.getsockname()[1], flush=True)
        config = uvicorn.Config("app:app", log_level="warning", access_log=False)
        uvicorn.Server(config).run(sockets=[sock])


@contextmanager
def fresh_server(db):
    env = dict(os.environ, TWIGGY_DB=str(db), PUBLIC_ORIGIN="", STEP_SECONDS="20")
    for key in ("TWIGGY_FIRESTORE_PROJECT", "TWIGGY_FIRESTORE_DATABASE", "K_SERVICE"):
        env.pop(key, None)
    with tempfile.TemporaryFile() as logs:
        process = subprocess.Popen(
            [sys.executable, "-X", "utf8", "-m", "scripts.verify", "--serve"],
            env=env,
            stdout=subprocess.PIPE,
            stderr=logs,
            text=True,
        )
        try:
            port = int(process.stdout.readline())
            with httpx.Client(
                base_url=f"http://127.0.0.1:{port}", trust_env=False, timeout=30
            ) as http:
                deadline = time.monotonic() + 60
                while True:
                    if process.poll() is not None or time.monotonic() >= deadline:
                        logs.seek(0)
                        raise RuntimeError(
                            "Local startup failed: "
                            + logs.read().decode(errors="replace")[-950:]
                        )
                    try:
                        health = http.get("/health").raise_for_status().json()
                        break
                    except httpx.ConnectError:
                        time.sleep(0.15)
                assert (
                    health["release"] == __version__
                    and health["restaurants"] == 120
                    and health["dishes"] == 3000
                ), health
                yield http
        finally:
            process.terminate()
            process.wait(timeout=15)
            process.stdout.close()


def run(module, *args):
    print("Checking", module, flush=True)
    subprocess.run(
        [sys.executable, "-X", "utf8", "-m", module, *args], check=True, timeout=240
    )


def suites(report):
    if not __debug__:
        raise SystemExit("Run with assertions enabled.")
    logging.disable(logging.INFO)
    suite = unittest.defaultTestLoader.discover("tests", top_level_dir=".")
    result = unittest.TextTestRunner(verbosity=1).run(suite)
    if not result.wasSuccessful() or result.skipped or result.testsRun < 73:
        raise SystemExit("Incomplete or failing unit/integration suite.")
    save(report, {"passed": result.testsRun, "skipped": 0})


def verify(full):
    if os.getenv("TWIGGY_FIRESTORE_PROJECT") or os.getenv("TWIGGY_FIRESTORE_DATABASE"):
        raise SystemExit(
            "Unset cloud database settings before running local verification."
        )
    if not __debug__:
        raise SystemExit("Run with assertions enabled.")
    started = datetime.now(timezone.utc)
    reports = Path("reports") / started.strftime("%Y%m%dT%H%M%S%fZ")
    if full:
        run("scripts.verify", "--suites", str(reports / "tests.json"))
    with tempfile.TemporaryDirectory() as work:
        db = Path(work) / "restart.db"
        with fresh_server(db) as http:
            if full:
                base = str(http.base_url).rstrip("/")
                for suite in ("samples", "dialogues"):
                    run(
                        "evaluations." + suite,
                        base,
                        "--json",
                        str(reports / (suite + ".json")),
                    )
                checks = ["mcp", "lifecycle", "ui", "workspaces", "recovery", "sound"]
                checks.append("delivery")
                for name in checks:
                    run("tests.e2e.check_" + name, base)
            session = (
                http.post("/api/eval/token", json={"diet": "veg", "budget": 500})
                .raise_for_status()
                .json()
            )
            auth = {"Authorization": "Bearer " + session["token"]}

            def tool(name, **params):
                return (
                    http.post("/api/tools/" + name, json=params, headers=auth)
                    .raise_for_status()
                    .json()
                )

            added = tool("add_to_cart", dish_id="D0001")
            preview = tool("preview_order")
            assert added["total"] == preview["total"] == 343
            placed = tool("place_order", confirmation_id=preview["confirmation_id"])
            tool("add_to_cart", dish_id="D0005")
        with fresh_server(db) as http:
            state = http.get("/api/state", headers=auth).raise_for_status().json()
            assert [o["order_id"] for o in state["orders"]] == [placed["order_id"]]
            assert [i["id"] for i in state["cart"]["items"]] == ["D0005"]
            assert (
                http.post(
                    "/api/tools/place_order",
                    json={"confirmation_id": preview["confirmation_id"]},
                    headers=auth,
                ).status_code
                == 400
            )
    print(
        "PASS: new database, restart, retained user session, order and cart, consumed approval rejected."
    )
    if full:
        summary = {
            "schema": 1,
            "release": __version__,
            "started_utc": started.isoformat(),
            "environment": "loopback",
            "python": platform.python_version(),
            "os": platform.system(),
            "checks_passed": [*checks, "restart"],
        }
        for name in ("tests", "samples", "dialogues"):
            summary[name] = json.loads((reports / (name + ".json")).read_text("utf8"))
        save(reports / "summary.json", summary)
        print("Verified summary:", reports / "summary.json")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--serve", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--suites", type=Path, help=argparse.SUPPRESS)
    parser.add_argument(
        "--full",
        action="store_true",
        help="Run tests, evaluations, SDK and browser journeys before restart.",
    )
    args = parser.parse_args()
    if args.serve:
        serve()
    elif args.suites:
        suites(args.suites)
    else:
        verify(args.full)
