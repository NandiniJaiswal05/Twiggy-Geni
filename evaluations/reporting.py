"""Common CLI and anonymous benchmark summaries. No application imports."""

import argparse
import json
import statistics
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "data" / "twiggy_genie_v1"


def arguments(description):
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("base", nargs="?", default="http://127.0.0.1:8090")
    parser.add_argument("--json", type=Path, help="Write a machine-readable result")
    return parser.parse_args()


def performance(calls, seconds):
    quantiles = statistics.quantiles(seconds, n=100, method="inclusive")
    return {
        "mean_tool_calls": round(statistics.mean(calls), 2),
        "latency_ms": {
            "mean": round(1000 * statistics.mean(seconds), 2),
            **{f"p{n}": round(1000 * quantiles[n - 1], 2) for n in (50, 95, 99)},
        },
        "model_api_usd": 0,
    }


def save(path, result):
    if path:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf8"
        )
