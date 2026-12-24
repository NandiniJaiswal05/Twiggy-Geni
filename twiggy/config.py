"""Validate environment settings before starting the API or loading the model."""

import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
CATALOGUE = ROOT / "data" / "twiggy_genie_v1"
MODEL = ROOT / "model"
STATIC = ROOT / "static"


@dataclass(frozen=True)
class Settings:
    db: str
    step_seconds: int
    public_origin: str
    http_logs: bool
    project: str
    database: str

    @classmethod
    def load(cls, env: Mapping[str, str]):
        def flag(name):
            value = env.get(name, "0")
            if value not in {"0", "1"}:
                raise ValueError(f"{name} must be 0 or 1")
            return value == "1"

        cloud_run = bool(env.get("K_SERVICE"))
        preview = flag("TWIGGY_EPHEMERAL_DEMO")
        project = env.get("TWIGGY_FIRESTORE_PROJECT", "").strip()
        database = env.get("TWIGGY_FIRESTORE_DATABASE", "").strip()
        if project or database:
            if not project or database != "twiggy-genie" or preview:
                raise ValueError(
                    "Set both dedicated Firestore settings and disable disposable mode"
                )
        elif cloud_run and not preview:
            raise ValueError(
                "Cloud Run requires Firestore or explicit disposable demo mode"
            )
        origin = env.get("PUBLIC_ORIGIN", "").removesuffix("/")
        if origin or cloud_run:
            try:
                url = urlsplit(origin)
                valid = (
                    url.scheme in ({"https"} if cloud_run else {"https", "http"})
                    and url.hostname
                    and url.username is None
                    and url.port != 0
                    and origin == f"{url.scheme}://{url.netloc}"
                    and not any(ch.isspace() for ch in origin)
                )
            except ValueError:
                valid = False
            if not valid:
                raise ValueError(
                    "Set PUBLIC_ORIGIN to a single origin without credentials or path"
                )
        db = env.get("TWIGGY_DB", str(ROOT / "twiggy.db"))
        if not db.strip():
            raise ValueError("TWIGGY_DB requires a file path")
        steps = env.get("STEP_SECONDS", "20")
        if not steps.isdecimal() or int(steps) < 1:
            raise ValueError("STEP_SECONDS must be a positive integer")
        return cls(db, int(steps), origin, flag("TWIGGY_HTTP_LOGS"), project, database)


settings = Settings.load(os.environ)
