"""Stable ASGI entry point: python -m uvicorn app:app --port 8090."""

from twiggy.api import app

__all__ = ["app"]
