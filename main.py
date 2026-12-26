"""Hardened Next.js + FastAPI AI chat starter backend.

This service exposes a small, typed FastAPI surface around an OpenAI Agents SDK
agent configured for Groq's OpenAI-compatible Chat Completions endpoint.
Secrets are read from the environment only; strict validation, allow-listed
CORS, optional API-key checks, per-client rate limiting, and sanitized upstream
errors keep the starter safe to expose in demos and small deployments.
"""

from __future__ import annotations

import asyncio
import hmac
import logging
import math
import os
import threading
import time
from collections import deque
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Annotated, Literal
from urllib.parse import urlsplit

from agents import Agent, OpenAIChatCompletionsModel, Runner, set_tracing_disabled
from dotenv import load_dotenv
from fastapi import FastAPI, Header, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from openai import AsyncOpenAI
from pydantic import BaseModel, ConfigDict, StringConstraints

load_dotenv()
set_tracing_disabled(disabled=True)

logger = logging.getLogger(__name__)

APP_NAME = "Next.js + FastAPI AI Starter"
APP_VERSION = "1.0.0"
SERVICE_NAME = "fastapi"
PROVIDER_NAME = "groq"
DEFAULT_MODEL = "openai/gpt-oss-120b"
DEFAULT_BASE_URL_EXAMPLE = "https://api.groq.com/openai/v1"
DEFAULT_CORS_ORIGINS: tuple[str, ...] = (
    "http://localhost:3000",
    "http://127.0.0.1:3000",
)
DEFAULT_RATE_LIMIT_REQUESTS = 20
DEFAULT_RATE_LIMIT_WINDOW_SECONDS = 60
DEFAULT_REQUEST_TIMEOUT_SECONDS = 30
MIN_CHAT_API_KEY_LENGTH = 16
MAX_MESSAGE_LENGTH = 4000
MAX_TRACKED_RATE_LIMIT_KEYS = 2048

AGENT_INSTRUCTIONS = (
    "You are a concise Python assistant. Answer questions about Python, its "
    "ecosystem, and practical software engineering. Prefer short, runnable "
    "examples when they make the answer clearer."
)

ChatRunner = Callable[[str], Awaitable[str]]


@dataclass(frozen=True, slots=True)
class Settings:
    """Validated runtime configuration loaded from environment variables."""

    groq_api_key: str = field(repr=False)
    base_url: str
    model_name: str = DEFAULT_MODEL
    cors_origins: tuple[str, ...] = DEFAULT_CORS_ORIGINS
    chat_api_key: str | None = field(default=None, repr=False)
    rate_limit_requests: int = DEFAULT_RATE_LIMIT_REQUESTS
    rate_limit_window_seconds: int = DEFAULT_RATE_LIMIT_WINDOW_SECONDS
    request_timeout_seconds: int = DEFAULT_REQUEST_TIMEOUT_SECONDS

    @classmethod
    def from_env(cls) -> Settings:
        """Build settings from the process environment, failing fast if invalid."""

        return cls(
            groq_api_key=_load_required_secret("GROQ_API_KEY"),
            base_url=_load_base_url(),
            model_name=_load_model_name(),
            cors_origins=_load_cors_origins(),
            chat_api_key=_load_optional_chat_api_key(),
            rate_limit_requests=_load_int_env(
                "RATE_LIMIT_REQUESTS",
                default=DEFAULT_RATE_LIMIT_REQUESTS,
                minimum=1,
                maximum=1000,
            ),
            rate_limit_window_seconds=_load_int_env(
                "RATE_LIMIT_WINDOW_SECONDS",
                default=DEFAULT_RATE_LIMIT_WINDOW_SECONDS,
                minimum=1,
                maximum=3600,
            ),
            request_timeout_seconds=_load_int_env(
                "REQUEST_TIMEOUT_SECONDS",
                default=DEFAULT_REQUEST_TIMEOUT_SECONDS,
                minimum=1,
                maximum=120,
            ),
        )


def _load_required_secret(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise RuntimeError(
            f"{name} is required. Copy .env.example to .env and configure a real value."
        )
    if any(character.isspace() for character in value):
        raise RuntimeError(f"{name} must not contain whitespace.")
    return value


def _load_optional_chat_api_key() -> str | None:
    value = os.getenv("CHAT_API_KEY", "").strip()
    if not value:
        return None
    if len(value) < MIN_CHAT_API_KEY_LENGTH:
        raise RuntimeError(
            f"CHAT_API_KEY must be at least {MIN_CHAT_API_KEY_LENGTH} characters when configured."
        )
    if any(character.isspace() for character in value):
        raise RuntimeError("CHAT_API_KEY must not contain whitespace.")
    return value


def _load_base_url() -> str:
    value = os.getenv("BASE_URL", "").strip()
    if not value:
        raise RuntimeError(
            "BASE_URL is required. Set it to the OpenAI-compatible provider endpoint, "
            f"for example {DEFAULT_BASE_URL_EXAMPLE}."
        )
    if any(character.isspace() for character in value):
        raise RuntimeError("BASE_URL must not contain whitespace.")
    try:
        parsed = urlsplit(value)
        _ = parsed.port
    except ValueError as exc:
        raise RuntimeError("BASE_URL must be a valid http(s) URL without invalid port.") from exc
    if (
        parsed.scheme not in {"http", "https"}
        or not parsed.hostname
        or parsed.username is not None
        or parsed.password is not None
        or parsed.query
        or parsed.fragment
    ):
        raise RuntimeError(
            "BASE_URL must be an http(s) URL without embedded credentials, query, or fragment."
        )
    return value


def _load_model_name() -> str:
    raw_value = os.getenv("MODEL_NAME", DEFAULT_MODEL)
    value = raw_value.strip() or DEFAULT_MODEL
    if len(value) > 100 or any(ord(character) < 32 for character in value):
        raise RuntimeError("MODEL_NAME must be 1-100 printable characters.")
    return value


def _load_cors_origins() -> tuple[str, ...]:
    raw_value = os.getenv("CORS_ORIGINS", "").strip()
    if not raw_value:
        return DEFAULT_CORS_ORIGINS

    origins: list[str] = []
    for item in raw_value.split(","):
        candidate = item.strip()
        if not candidate:
            continue
        if candidate == "*":
            raise RuntimeError(
                "CORS_ORIGINS must list explicit origins; '*' is not permitted with this starter."
            )
        normalized = candidate.rstrip("/")
        if any(character.isspace() for character in normalized):
            raise RuntimeError("CORS_ORIGINS entries must not contain whitespace.")
        try:
            parsed = urlsplit(normalized)
            _ = parsed.port
        except ValueError as exc:
            raise RuntimeError(f"CORS_ORIGINS contains an invalid origin: {candidate!r}") from exc
        if (
            parsed.scheme not in {"http", "https"}
            or not parsed.hostname
            or parsed.username is not None
            or parsed.password is not None
            or parsed.path not in {"", "/"}
            or parsed.query
            or parsed.fragment
        ):
            raise RuntimeError(
                f"CORS_ORIGINS contains an invalid origin: {candidate!r}. "
                "Use scheme://host[:port] with no path."
            )
        origin = f"{parsed.scheme}://{parsed.netloc}"
        if origin not in origins:
            origins.append(origin)

    if not origins:
        raise RuntimeError("CORS_ORIGINS must contain at least one valid origin when set.")
    return tuple(origins)


def _load_int_env(name: str, *, default: int, minimum: int, maximum: int) -> int:
    raw_value = os.getenv(name, "").strip()
    if not raw_value:
        return default
    try:
        value = int(raw_value)
    except ValueError as exc:
        raise RuntimeError(f"{name} must be an integer between {minimum} and {maximum}.") from exc
    if not minimum <= value <= maximum:
        raise RuntimeError(f"{name} must be between {minimum} and {maximum}.")
    return value


def _utc_timestamp() -> str:
    """Return the current UTC time as an ISO-8601 string with a Z suffix."""

    return datetime.now(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _build_agent_runner(settings: Settings) -> ChatRunner:
    client = AsyncOpenAI(
        api_key=settings.groq_api_key,
        base_url=settings.base_url,
        timeout=float(settings.request_timeout_seconds),
        max_retries=1,
    )
    # Groq's OpenAI-compatible API is routed through Chat Completions
    # (POST /chat/completions) rather than the OpenAI Responses endpoint.
    model = OpenAIChatCompletionsModel(openai_client=client, model=settings.model_name)
    agent = Agent(
        name="Python Assistant",
        instructions=AGENT_INSTRUCTIONS,
        model=model,
    )

    async def run(message: str) -> str:
        result = await Runner.run(agent, message)
        return str(result.final_output or "")

    return run


class InMemoryRateLimiter:
    """Thread-safe per-client sliding-window limiter for a single process."""

    def __init__(
        self,
        max_requests: int,
        window_seconds: int,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if max_requests < 1 or window_seconds < 1:
            raise ValueError("Rate limit settings must be positive integers.")
        self._max_requests = max_requests
        self._window_seconds = window_seconds
        self._clock = clock
        self._lock = threading.Lock()
        self._hits: dict[str, deque[float]] = {}

    def check(self, key: str) -> tuple[bool, int]:
        """Record a hit when allowed; return (allowed, retry_after_seconds)."""

        now = self._clock()
        with self._lock:
            if len(self._hits) > MAX_TRACKED_RATE_LIMIT_KEYS:
                self._prune_stale_keys(now)
            window_start = now - self._window_seconds
            hits = self._hits.get(key)
            if hits is None:
                hits = deque()
                self._hits[key] = hits
            while hits and hits[0] <= window_start:
                hits.popleft()
            if len(hits) >= self._max_requests:
                retry_after = max(1, math.ceil(self._window_seconds - (now - hits[0])))
                return False, retry_after
            hits.append(now)
            return True, 0

    def _prune_stale_keys(self, now: float) -> None:
        window_start = now - self._window_seconds
        stale = [key for key, hits in self._hits.items() if not hits or hits[-1] <= window_start]
        for key in stale:
            del self._hits[key]


class RootResponse(BaseModel):
    message: str


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"
    service: Literal["fastapi"] = "fastapi"
    provider: Literal["groq"] = "groq"
    model: str
    version: str = APP_VERSION


class ChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    message: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True,
            min_length=1,
            max_length=MAX_MESSAGE_LENGTH,
        ),
    ]


class ChatResponse(BaseModel):
    response: str
    model: str
    latency_ms: int
    timestamp: str


def _sanitize_validation_errors(exc: RequestValidationError) -> list[dict[str, object]]:
    details: list[dict[str, object]] = []
    for error in exc.errors():
        raw_location = error.get("loc", ())
        location = (
            [str(part) for part in raw_location]
            if isinstance(raw_location, (list, tuple))
            else [str(raw_location)]
        )
        details.append(
            {
                "type": str(error.get("type", "value_error")),
                "loc": location,
                "msg": str(error.get("msg", "Invalid request value.")),
            }
        )
    return details


def create_app(
    settings: Settings | None = None,
    chat_runner: ChatRunner | None = None,
) -> FastAPI:
    """Create the FastAPI app; tests can inject settings and a fake runner."""

    resolved_settings = settings or Settings.from_env()
    runner = chat_runner or _build_agent_runner(resolved_settings)
    rate_limiter = InMemoryRateLimiter(
        max_requests=resolved_settings.rate_limit_requests,
        window_seconds=resolved_settings.rate_limit_window_seconds,
    )

    application = FastAPI(
        title=APP_NAME,
        version=APP_VERSION,
        description=(
            "Starter API for a Next.js chat interface and live FastAPI inspector, "
            "backed by an OpenAI Agents SDK agent running on Groq's OpenAI-compatible endpoint."
        ),
    )
    application.add_middleware(
        CORSMiddleware,
        allow_origins=list(resolved_settings.cors_origins),
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Content-Type", "X-API-Key"],
    )

    @application.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        _request: Request,
        exc: RequestValidationError,
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            content={"detail": _sanitize_validation_errors(exc)},
        )

    @application.get("/", response_model=RootResponse, tags=["system"])
    def read_root() -> RootResponse:
        return RootResponse(message="Hello from Sohail!")

    @application.get("/health", response_model=HealthResponse, tags=["system"])
    def health() -> HealthResponse:
        return HealthResponse(model=resolved_settings.model_name)

    @application.post("/chat", response_model=ChatResponse, tags=["chat"])
    async def chat(
        payload: ChatRequest,
        raw_request: Request,
        x_api_key: Annotated[str | None, Header(alias="X-API-Key")] = None,
    ) -> ChatResponse:
        configured_key = resolved_settings.chat_api_key
        if configured_key is not None and not hmac.compare_digest(
            (x_api_key or "").encode(),
            configured_key.encode(),
        ):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or missing API key.",
                headers={"WWW-Authenticate": "ApiKey"},
            )

        client_key = raw_request.client.host if raw_request.client is not None else "unknown"
        allowed, retry_after = rate_limiter.check(client_key)
        if not allowed:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Rate limit exceeded. Please try again shortly.",
                headers={"Retry-After": str(retry_after)},
            )

        started_at = time.perf_counter()
        try:
            answer = await asyncio.wait_for(
                runner(payload.message),
                timeout=resolved_settings.request_timeout_seconds,
            )
        except TimeoutError:
            raise HTTPException(
                status_code=status.HTTP_504_GATEWAY_TIMEOUT,
                detail="The AI provider timed out. Please try again.",
            ) from None
        except Exception as exc:
            logger.warning("Chat provider request failed (%s)", type(exc).__name__)
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="The AI provider is temporarily unavailable.",
            ) from None
        latency_ms = max(0, round((time.perf_counter() - started_at) * 1000))

        cleaned_answer = answer.strip()
        if not cleaned_answer:
            logger.warning("Chat provider returned an empty response")
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="The AI provider returned an empty response.",
            )
        return ChatResponse(
            response=cleaned_answer,
            model=resolved_settings.model_name,
            latency_ms=latency_ms,
            timestamp=_utc_timestamp(),
        )

    return application


app = create_app()
