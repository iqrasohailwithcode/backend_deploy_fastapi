"""Vercel Python entrypoint that re-exports the existing FastAPI application.

The Vercel FastAPI preset can also discover ``main.py`` directly; this module
keeps the app discoverable under the conventional ``api`` directory without
changing local ``uvicorn main:app`` execution or the test suite.
"""

from main import app

__all__ = ["app"]
