"""Opt-in live Groq smoke test.

Skipped unless ``RUN_LIVE_GROQ=1`` is set. Reads ``GROQ_API_KEY`` from a local
``.env`` file or the process environment; never embeds credentials here.
"""

from __future__ import annotations

import os
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from dotenv import dotenv_values
from fastapi.testclient import TestClient

import main

pytestmark = pytest.mark.skipif(
    os.getenv("RUN_LIVE_GROQ") != "1",
    reason="set RUN_LIVE_GROQ=1 to run the live Groq smoke test",
)

ENV_FILE = Path(__file__).resolve().parent.parent / ".env"
PLACEHOLDER_GROQ_API_KEY = "test-placeholder-groq-key"


def _live_setting(name: str, default: str | None = None) -> str | None:
    if ENV_FILE.is_file():
        file_value = (dotenv_values(ENV_FILE).get(name) or "").strip()
        if file_value:
            return file_value
    process_value = os.getenv(name, "").strip()
    return process_value or default


def _live_settings() -> main.Settings:
    api_key = _live_setting("GROQ_API_KEY")
    if not api_key or api_key == PLACEHOLDER_GROQ_API_KEY:
        pytest.skip("GROQ_API_KEY is not configured in .env or the environment")
    return main.Settings(
        groq_api_key=api_key,
        base_url=_live_setting("BASE_URL", main.DEFAULT_BASE_URL_EXAMPLE)
        or main.DEFAULT_BASE_URL_EXAMPLE,
        model_name=_live_setting("MODEL_NAME", main.DEFAULT_MODEL) or main.DEFAULT_MODEL,
        request_timeout_seconds=60,
    )


def test_live_groq_full_chat_response() -> None:
    settings = _live_settings()
    with TestClient(main.create_app(settings=settings)) as client:
        health = client.get("/health")
        assert health.status_code == 200
        assert health.json() == {
            "status": "ok",
            "service": "fastapi",
            "provider": "groq",
            "model": settings.model_name,
            "version": main.APP_VERSION,
        }

        response = client.post(
            "/chat",
            json={"message": "Reply with one short sentence confirming the API is online."},
        )

    assert response.status_code == 200, response.text
    payload = response.json()
    assert set(payload) == {"response", "model", "latency_ms", "timestamp"}
    assert isinstance(payload["response"], str)
    assert payload["response"].strip()
    assert payload["model"] == settings.model_name
    latency_ms = payload["latency_ms"]
    assert isinstance(latency_ms, int)
    assert not isinstance(latency_ms, bool)
    assert latency_ms >= 0
    timestamp = payload["timestamp"]
    assert isinstance(timestamp, str)
    assert timestamp.endswith("Z")
    parsed = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
    assert parsed.utcoffset() == timedelta(0)
    assert abs((datetime.now(UTC) - parsed).total_seconds()) < 60
