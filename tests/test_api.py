"""Contract, security, validation, rate-limit, metadata, and configuration tests."""

from __future__ import annotations

import asyncio
import secrets
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient

import main


def make_settings(**overrides: Any) -> main.Settings:
    values: dict[str, Any] = {
        "groq_api_key": secrets.token_urlsafe(24),
        "base_url": "https://api.groq.com/openai/v1",
        "model_name": "test-model",
        "cors_origins": ("http://localhost:3000",),
        "chat_api_key": None,
        "rate_limit_requests": 20,
        "rate_limit_window_seconds": 60,
        "request_timeout_seconds": 30,
    }
    values.update(overrides)
    return main.Settings(**values)


def static_runner(reply: str = "Use dataclasses for structured data.") -> main.ChatRunner:
    async def run(_message: str) -> str:
        return reply

    return run


def assert_chat_metadata(payload: dict[str, Any], *, model: str = "test-model") -> None:
    assert set(payload) == {"response", "model", "latency_ms", "timestamp"}
    assert payload["model"] == model
    latency_ms = payload["latency_ms"]
    assert isinstance(latency_ms, int)
    assert not isinstance(latency_ms, bool)
    assert 0 <= latency_ms < 10_000
    timestamp = payload["timestamp"]
    assert isinstance(timestamp, str)
    assert timestamp.endswith("Z")
    parsed = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
    assert parsed.utcoffset() == timedelta(0)
    assert abs((datetime.now(UTC) - parsed).total_seconds()) < 60


def test_root(client: TestClient) -> None:
    response = client.get("/")
    assert response.status_code == 200
    assert response.json() == {"message": "Hello from Sohail!"}


def test_health(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "service": "fastapi",
        "provider": "groq",
        "model": "test-model",
        "version": "1.0.0",
    }


def test_health_reports_configured_model() -> None:
    settings = make_settings(model_name="llama-3.3-70b-versatile")
    client = TestClient(main.create_app(settings=settings, chat_runner=static_runner()))
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["service"] == "fastapi"
    assert body["provider"] == "groq"
    assert body["model"] == "llama-3.3-70b-versatile"
    assert body["version"] == main.APP_VERSION


def test_provider_defaults() -> None:
    assert main.PROVIDER_NAME == "groq"
    assert main.SERVICE_NAME == "fastapi"
    assert main.DEFAULT_MODEL == "llama-3.3-70b-versatile"
    assert main.DEFAULT_BASE_URL_EXAMPLE == "https://api.groq.com/openai/v1"


def test_openapi_metadata(client: TestClient) -> None:
    schema = client.get("/openapi.json").json()
    assert schema["info"]["title"] == main.APP_NAME
    assert schema["info"]["version"] == "1.0.0"
    description = schema["info"]["description"]
    assert "Groq" in description
    assert "live FastAPI inspector" in description
    assert set(schema["paths"]) == {"/", "/health", "/chat"}


def test_chat_success_trims_message_and_calls_runner() -> None:
    received: list[str] = []

    async def echo(message: str) -> str:
        received.append(message)
        return "  Python lists are mutable sequences.  "

    client = TestClient(main.create_app(settings=make_settings(), chat_runner=echo))
    response = client.post("/chat", json={"message": "  What is a list?  "})
    assert response.status_code == 200
    body = response.json()
    assert body["response"] == "Python lists are mutable sequences."
    assert_chat_metadata(body)
    assert received == ["What is a list?"]


def test_chat_returns_configured_model() -> None:
    settings = make_settings(model_name="llama-3.3-70b-versatile")
    client = TestClient(main.create_app(settings=settings, chat_runner=static_runner()))
    response = client.post("/chat", json={"message": "hello"})
    assert response.status_code == 200
    assert_chat_metadata(response.json(), model="llama-3.3-70b-versatile")


def test_chat_latency_reflects_runner_duration() -> None:
    async def delayed(_message: str) -> str:
        await asyncio.sleep(0.06)
        return "Delayed answer."

    client = TestClient(main.create_app(settings=make_settings(), chat_runner=delayed))
    response = client.post("/chat", json={"message": "hello"})
    assert response.status_code == 200
    body = response.json()
    assert body["response"] == "Delayed answer."
    assert_chat_metadata(body)
    assert 40 <= body["latency_ms"] < 5000


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"message": ""},
        {"message": "   \t\n  "},
        {"message": "a" * (main.MAX_MESSAGE_LENGTH + 1)},
        {"message": "hi", "unexpected": "field"},
        {"message": 123},
        {"message": ["not", "a", "string"]},
    ],
)
def test_chat_rejects_invalid_payloads(
    client: TestClient,
    payload: dict[str, Any],
) -> None:
    response = client.post("/chat", json=payload)
    assert response.status_code == 422
    body = response.json()
    assert isinstance(body["detail"], list)
    assert body["detail"]
    for error in body["detail"]:
        assert set(error) == {"type", "loc", "msg"}


def test_chat_rejects_raw_nan_json_safely(client: TestClient) -> None:
    response = client.post(
        "/chat",
        content='{"message": NaN}',
        headers={"Content-Type": "application/json"},
    )
    assert response.status_code == 422
    body = response.json()
    assert isinstance(body["detail"], list)
    assert set(body["detail"][0]) == {"type", "loc", "msg"}


def test_chat_accepts_max_length_message(client: TestClient) -> None:
    message = "x" * main.MAX_MESSAGE_LENGTH
    response = client.post("/chat", json={"message": message})
    assert response.status_code == 200
    body = response.json()
    assert body["response"] == "Use dataclasses for structured data."
    assert_chat_metadata(body)


def test_upstream_error_is_sanitized() -> None:
    async def failing(_message: str) -> str:
        raise RuntimeError("provider-internal-detail-that-must-not-leak")

    client = TestClient(main.create_app(settings=make_settings(), chat_runner=failing))
    response = client.post("/chat", json={"message": "hello"})
    assert response.status_code == 502
    assert response.json() == {"detail": "The AI provider is temporarily unavailable."}
    assert "provider-internal-detail" not in response.text


def test_empty_upstream_response_returns_502() -> None:
    client = TestClient(main.create_app(settings=make_settings(), chat_runner=static_runner("   ")))
    response = client.post("/chat", json={"message": "hello"})
    assert response.status_code == 502
    assert response.json() == {"detail": "The AI provider returned an empty response."}


def test_upstream_timeout_returns_504() -> None:
    async def slow(_message: str) -> str:
        await asyncio.sleep(1.2)
        return "too late"

    settings = make_settings(request_timeout_seconds=1)
    client = TestClient(main.create_app(settings=settings, chat_runner=slow))
    response = client.post("/chat", json={"message": "hello"})
    assert response.status_code == 504
    assert response.json() == {"detail": "The AI provider timed out. Please try again."}


def test_rate_limit_returns_429_with_retry_after() -> None:
    settings = make_settings(rate_limit_requests=2, rate_limit_window_seconds=60)
    client = TestClient(main.create_app(settings=settings, chat_runner=static_runner()))
    first = client.post("/chat", json={"message": "one"})
    second = client.post("/chat", json={"message": "two"})
    third = client.post("/chat", json={"message": "three"})
    assert first.status_code == 200
    assert second.status_code == 200
    assert third.status_code == 429
    assert third.json() == {"detail": "Rate limit exceeded. Please try again shortly."}
    retry_after = third.headers["Retry-After"]
    assert retry_after.isdigit()
    assert 1 <= int(retry_after) <= 60


def test_optional_api_key_is_enforced() -> None:
    api_key = secrets.token_urlsafe(24)
    settings = make_settings(chat_api_key=api_key)
    client = TestClient(main.create_app(settings=settings, chat_runner=static_runner()))

    missing = client.post("/chat", json={"message": "hello"})
    wrong = client.post(
        "/chat",
        json={"message": "hello"},
        headers={"X-API-Key": secrets.token_urlsafe(24)},
    )
    non_ascii = client.post(
        "/chat",
        json={"message": "hello"},
        headers={b"X-API-Key": "wrong-caf\u00e9-key-value".encode()},
    )
    accepted = client.post(
        "/chat",
        json={"message": "hello"},
        headers={"X-API-Key": api_key},
    )
    assert missing.status_code == 401
    assert wrong.status_code == 401
    assert non_ascii.status_code == 401
    assert missing.json() == {"detail": "Invalid or missing API key."}
    assert missing.headers.get("WWW-Authenticate") == "ApiKey"
    assert accepted.status_code == 200
    body = accepted.json()
    assert body["response"] == "Use dataclasses for structured data."
    assert_chat_metadata(body)


def test_cors_allowlist_and_no_credentials() -> None:
    origin = "https://app.example.test"
    settings = make_settings(cors_origins=(origin,))
    client = TestClient(main.create_app(settings=settings, chat_runner=static_runner()))

    allowed = client.get("/health", headers={"Origin": origin})
    assert allowed.status_code == 200
    assert allowed.headers.get("access-control-allow-origin") == origin
    assert "access-control-allow-credentials" not in allowed.headers

    disallowed = client.get("/health", headers={"Origin": "https://evil.example.test"})
    assert disallowed.status_code == 200
    assert "access-control-allow-origin" not in disallowed.headers

    preflight = client.options(
        "/chat",
        headers={
            "Origin": origin,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "Content-Type, X-API-Key",
        },
    )
    assert preflight.status_code == 200
    assert preflight.headers.get("access-control-allow-origin") == origin


def test_rate_limiter_is_thread_safe() -> None:
    limiter = main.InMemoryRateLimiter(max_requests=25, window_seconds=3600)
    with ThreadPoolExecutor(max_workers=10) as pool:
        results = list(pool.map(limiter.check, ["client"] * 80))
    allowed = [item for item in results if item[0]]
    denied = [item for item in results if not item[0]]
    assert len(allowed) == 25
    assert len(denied) == 55
    assert all(retry_after >= 1 for _, retry_after in denied)


def test_settings_from_env_loads_valid_configuration(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    secret_key = secrets.token_urlsafe(24)
    chat_key = secrets.token_urlsafe(24)
    monkeypatch.setenv("GROQ_API_KEY", secret_key)
    monkeypatch.setenv("BASE_URL", "https://api.groq.com/openai/v1")
    monkeypatch.setenv("MODEL_NAME", "custom-groq-model")
    monkeypatch.setenv("CORS_ORIGINS", "https://app.example.test/, http://localhost:3000")
    monkeypatch.setenv("CHAT_API_KEY", chat_key)
    monkeypatch.setenv("RATE_LIMIT_REQUESTS", "7")
    monkeypatch.setenv("RATE_LIMIT_WINDOW_SECONDS", "30")
    monkeypatch.setenv("REQUEST_TIMEOUT_SECONDS", "15")

    settings = main.Settings.from_env()
    assert settings.groq_api_key == secret_key
    assert settings.base_url == "https://api.groq.com/openai/v1"
    assert settings.model_name == "custom-groq-model"
    assert settings.cors_origins == ("https://app.example.test", "http://localhost:3000")
    assert settings.chat_api_key == chat_key
    assert settings.rate_limit_requests == 7
    assert settings.rate_limit_window_seconds == 30
    assert settings.request_timeout_seconds == 15
    assert secret_key not in repr(settings)
    assert chat_key not in repr(settings)


def test_settings_from_env_uses_defaults(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GROQ_API_KEY", secrets.token_urlsafe(24))
    monkeypatch.setenv("BASE_URL", "https://api.groq.com/openai/v1")
    for name in (
        "MODEL_NAME",
        "CORS_ORIGINS",
        "CHAT_API_KEY",
        "RATE_LIMIT_REQUESTS",
        "RATE_LIMIT_WINDOW_SECONDS",
        "REQUEST_TIMEOUT_SECONDS",
    ):
        monkeypatch.delenv(name, raising=False)

    settings = main.Settings.from_env()
    assert settings.model_name == "llama-3.3-70b-versatile"
    assert settings.cors_origins == main.DEFAULT_CORS_ORIGINS
    assert settings.chat_api_key is None
    assert settings.rate_limit_requests == main.DEFAULT_RATE_LIMIT_REQUESTS
    assert settings.rate_limit_window_seconds == main.DEFAULT_RATE_LIMIT_WINDOW_SECONDS
    assert settings.request_timeout_seconds == main.DEFAULT_REQUEST_TIMEOUT_SECONDS


@pytest.mark.parametrize(
    ("name", "bad_value"),
    [
        ("GROQ_API_KEY", ""),
        ("GROQ_API_KEY", "has space"),
        ("BASE_URL", ""),
        ("BASE_URL", "ftp://example.test/v1"),
        ("BASE_URL", "https://user:pass@example.test/v1"),
        ("BASE_URL", "https://example.test/v1?token=abc"),
        ("CORS_ORIGINS", "*"),
        ("CORS_ORIGINS", "https://app.example.test/path"),
        ("CORS_ORIGINS", "http://user:pass@app.example.test"),
        ("CHAT_API_KEY", "too-short"),
        ("RATE_LIMIT_REQUESTS", "0"),
        ("RATE_LIMIT_REQUESTS", "not-a-number"),
        ("RATE_LIMIT_WINDOW_SECONDS", "99999"),
        ("REQUEST_TIMEOUT_SECONDS", "0"),
        ("MODEL_NAME", "x" * 101),
    ],
)
def test_settings_from_env_rejects_invalid_values(
    monkeypatch: pytest.MonkeyPatch,
    name: str,
    bad_value: str,
) -> None:
    for env_name in (
        "GROQ_API_KEY",
        "BASE_URL",
        "MODEL_NAME",
        "CORS_ORIGINS",
        "CHAT_API_KEY",
        "RATE_LIMIT_REQUESTS",
        "RATE_LIMIT_WINDOW_SECONDS",
        "REQUEST_TIMEOUT_SECONDS",
    ):
        monkeypatch.delenv(env_name, raising=False)
    monkeypatch.setenv("GROQ_API_KEY", secrets.token_urlsafe(24))
    monkeypatch.setenv("BASE_URL", "https://api.groq.com/openai/v1")
    monkeypatch.setenv(name, bad_value)
    with pytest.raises(RuntimeError):
        main.Settings.from_env()


def test_missing_required_env_fails_fast(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.delenv("BASE_URL", raising=False)
    with pytest.raises(RuntimeError, match="GROQ_API_KEY is required"):
        main.Settings.from_env()


def test_default_app_is_configured(client: TestClient) -> None:
    response = client.post("/chat", json={"message": "   "})
    assert response.status_code == 422


@pytest.fixture
def client() -> Iterator[TestClient]:
    with TestClient(
        main.create_app(settings=make_settings(), chat_runner=static_runner())
    ) as test_client:
        yield test_client
