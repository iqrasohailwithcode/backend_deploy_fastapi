<div align="center">

# Next.js + FastAPI AI Starter

**Production-grade AI chat foundation for international engineering teams — deployed live on Vercel with FastAPI observability, a hardened API boundary, and a live-verified Groq integration in one typed Next.js + Python stack.**

[![GitHub Actions CI](https://img.shields.io/badge/GitHub_Actions_CI-3%2F3_passing-22C55E?logo=githubactions&logoColor=white)](https://github.com/Sohail-AI-Architect/nextjs-fastapi-ai-starter/actions/workflows/ci.yml)
[![Next.js](https://img.shields.io/badge/Next.js-16.5.3-000000?logo=nextdotjs&logoColor=white)](https://nextjs.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.168.5-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![OpenAI Agents SDK](https://img.shields.io/badge/OpenAI_Agents_SDK-0.30.0-412991?logo=openai&logoColor=white)](https://openai.github.io/openai-agents-python/)
[![Groq](https://img.shields.io/badge/Groq-openai%2Fgpt--oss--120b-F55036)](https://groq.com/)
[![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org)
[![License: MIT](https://img.shields.io/badge/License-MIT-38BDF8.svg)](LICENSE)

[Overview](#executive-overview) · [Live Deployment](#live-deployment) · [Architecture](#architecture) · [API Contract](#api-contract) · [Quick Start](#quick-start) · [Deployment](#production-deployment) · [Quality Gates](#verified-quality-gates)

**Live on Vercel:** [Next.js frontend](https://nextjs-fastapi-ai-starter.vercel.app) · [FastAPI backend health](https://nextjs-fastapi-ai-api.vercel.app/health)

</div>

---

## Executive Overview

This repository is a client-ready reference architecture for shipping AI chat products on a modern TypeScript + Python stack. It pairs a handcrafted Next.js 16 App Router interface with a hardened FastAPI backend, the OpenAI Agents SDK, and Groq's OpenAI-compatible Chat Completions API. Everything is typed end to end, instrumented for live inspection, and enforced by a three-job CI pipeline from day one. The reference deployment runs both services as separate Vercel projects from this single repository and is verified live end to end.

### Key Differentiators

- **Live FastAPI observability** — every assistant reply carries server-measured `latency_ms`, `model`, and a UTC `timestamp`; the built-in API Inspector shows the last HTTP status (`200 OK`, `422`, `429`, `502`, `504`, …), browser round-trip latency, and toggleable formatted Request / Response JSON with one-click Copy.
- **Hardened API boundary** — strict Pydantic v2 validation with `extra="forbid"`, a trimmed `1–4000` character message cap, explicit CORS allowlist without wildcards or credentials, thread-safe per-client rate limiting, optional constant-time `X-API-Key` protection, `504` upstream timeouts, and sanitized `502` provider failures that never leak internals.
- **Zero-vulnerability Next.js 16 frontend** — Next.js `16.5.3`, React `19.3.1`, TypeScript `5.9.3`, Tailwind CSS v4, ESLint flat config, and a production dependency audit reporting `0` vulnerabilities.
- **Live-verified Groq integration** — OpenAI Agents SDK `0.30.0` routed through `OpenAIChatCompletionsModel` to Groq `openai/gpt-oss-120b`; the opt-in live smoke test validates `/health` and the full `/chat` response shape against the real provider.
- **International-client ready** — clean dark editorial UI (`#0B0E13` canvas, `#11151C` surface, `#38BDF8` accent), responsive split workspace, accessible focus states, reduced-motion support, and PowerShell + macOS/Linux setup paths.
- **No secrets in git** — all credentials are read from a gitignored `.env` at runtime; `.env.example` holds placeholders only, and `scripts/ci_hygiene.py` rejects key-like literals and forbidden files.

## Live Deployment

Both services are deployed in production on Vercel from this repository and were verified live end to end.

| Service | Vercel project | Live URL | Verified |
|---|---|---|---|
| **Frontend** | `nextjs-fastapi-ai-starter` | [nextjs-fastapi-ai-starter.vercel.app](https://nextjs-fastapi-ai-starter.vercel.app) | `200 OK`; browser UI shows `FastAPI Connected · Groq · openai/gpt-oss-120b`, rendered a live reply with `353ms · 200 OK`, inspector recorded `200 OK`, and 0 console errors |
| **Backend** | `nextjs-fastapi-ai-api` | [nextjs-fastapi-ai-api.vercel.app](https://nextjs-fastapi-ai-api.vercel.app) | `GET /health` → `200` with `provider: "groq"` and `model: "openai/gpt-oss-120b"`; `POST /chat` → `200` with a live Groq reply plus `model`, `latency_ms`, and UTC `timestamp`; CORS preflight → `200` for the frontend origin |

- **Backend production environment:** `GROQ_API_KEY` (Vercel Secret), `BASE_URL=https://api.groq.com/openai/v1`, `MODEL_NAME=openai/gpt-oss-120b`, and `CORS_ORIGINS=https://nextjs-fastapi-ai-starter.vercel.app`.
- **Frontend production environment:** `NEXT_PUBLIC_API_URL=https://nextjs-fastapi-ai-api.vercel.app`.
- **Public demo boundary:** the live URLs are a shared, stateless demo protected by per-instance rate limits. Do not paste secrets, private data, or production credentials into the chat prompt.

## Live FastAPI Inspector

- **Top-bar status pill** polls `GET /health` on load and on Refresh, showing green `FastAPI Connected` or red `Backend Offline` alongside `Groq · <model>`.
- **Split workspace** pairs the chat stream on the left with a collapsible API Inspector on the right; the inspector stacks cleanly on mobile.
- **Message latency badges** annotate each assistant reply with the backend `latency_ms` and HTTP status, for example `180ms · 200 OK`.
- **API Inspector** exposes a `POST /chat` badge, the last HTTP status, browser-measured round-trip latency in milliseconds, and formatted Request / Response JSON tabs with a Copy button. API keys are never rendered or copied into inspected payloads.

## Architecture

```mermaid
flowchart LR
    UI["Next.js 16 UI<br/>Live API Inspector"] -->|"GET /health"| Boundary["FastAPI Security Boundary<br/>CORS · Rate Limiter · Validation · Optional X-API-Key"]
    UI -->|"POST /chat"| Boundary
    Boundary -->|"Validated prompt · 1–4000 chars"| Agents["OpenAI Agents SDK<br/>Python Assistant"]
    Agents -->|"Chat Completions"| Groq["Groq API<br/>openai/gpt-oss-120b"]
    Groq -->|"Model reply"| Agents
    Agents -->|"response"| Boundary
    Boundary -->|"Response + telemetry metadata<br/>response · model · latency_ms · timestamp"| UI
    Boundary -->|"Safe failures"| Errors["Sanitized Errors<br/>401 · 422 · 429 · 502 · 504"]
```

The browser calls FastAPI directly at `NEXT_PUBLIC_API_URL` (default `http://127.0.0.1:8000`). FastAPI validates the request, applies CORS and rate limits, optionally verifies `X-API-Key`, and runs the OpenAI Agents SDK agent against Groq's OpenAI-compatible endpoint. Upstream failures are mapped to sanitized HTTP responses; provider details stay in server logs. The Mermaid diagram above is validated live against `mermaid.ink` (HTTP 200, valid SVG).

## API Contract

| Method | Path | Auth | Purpose | Success response |
|---|---|---|---|---|
| `GET` | `/` | None | Service greeting | `200` `{"message": "Hello from Sohail!"}` |
| `GET` | `/health` | None | Liveness, provider, model, and version metadata | `200` object with `status`, `service`, `provider`, `model`, `version` |
| `POST` | `/chat` | Optional `X-API-Key` when `CHAT_API_KEY` is set | Validated prompt to the Groq-backed agent | `200` object with `response`, `model`, `latency_ms`, `timestamp` |

### Sample Payloads

**`GET /health` — `200 OK`**

```json
{
  "status": "ok",
  "service": "fastapi",
  "provider": "groq",
  "model": "openai/gpt-oss-120b",
  "version": "1.0.0"
}
```

**`POST /chat` request**

```json
{
  "message": "Explain Python decorators with a short example."
}
```

**`POST /chat` — `200 OK`**

```json
{
  "response": "A decorator is a function that wraps another function, letting you add behavior before or after it runs without changing its source code.",
  "model": "openai/gpt-oss-120b",
  "latency_ms": 412,
  "timestamp": "2026-12-26T12:00:00.000Z"
}
```

### Request and Response Rules

- `message` is required, trimmed, and must be **1–4000 characters** after trimming.
- Unknown fields are rejected with `422` because `ChatRequest` uses `extra="forbid"`.
- Validation errors return sanitized JSON containing only `type`, `loc`, and `msg` — submitted input is never echoed.
- `model` echoes the configured `MODEL_NAME`; `latency_ms` is a non-negative integer measuring the upstream agent call; `timestamp` is UTC ISO-8601 ending in `Z`.
- `401` invalid or missing API key (includes `WWW-Authenticate: ApiKey`), `422` validation error, `429` rate limit (includes `Retry-After`), `502` provider error or empty reply, `504` provider timeout.
- Error responses use `{"detail": "message"}` and never expose stack traces, upstream payloads, or provider internals.
- Rate limiting defaults to **20 requests per 60 seconds per client IP** and is configurable through environment variables.

### Example Requests

```bash
curl http://127.0.0.1:8000/health

curl -X POST http://127.0.0.1:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "Explain Python decorators with a short example."}'

# Only when CHAT_API_KEY is configured:
curl -X POST http://127.0.0.1:8000/chat \
  -H "Content-Type: application/json" \
  -H "X-API-Key: <your-chat-api-key>" \
  -d '{"message": "What is a context manager?"}'
```

Interactive OpenAPI documentation is available at `http://127.0.0.1:8000/docs` while the backend runs.

## Quick Start

### Prerequisites

- **Python 3.11+**
- **Node.js 20.9+** (Node 24 LTS recommended)
- A **Groq API key** from [console.groq.com/keys](https://console.groq.com/keys)

### 1. Clone and Configure

Create the gitignored `.env` from the placeholder template and set `GROQ_API_KEY` to your real key. Never commit `.env` or expose the key in browser code.

**macOS / Linux**

```bash
git clone https://github.com/Sohail-AI-Architect/nextjs-fastapi-ai-starter.git
cd nextjs-fastapi-ai-starter
cp .env.example .env
# Edit .env and set GROQ_API_KEY to your real key.
```

**Windows PowerShell**

```powershell
git clone https://github.com/Sohail-AI-Architect/nextjs-fastapi-ai-starter.git
Set-Location nextjs-fastapi-ai-starter
Copy-Item .env.example .env
# Edit .env and set GROQ_API_KEY to your real key.
```

Minimal local `.env` placeholders:

```dotenv
GROQ_API_KEY=your_groq_api_key_here
BASE_URL=https://api.groq.com/openai/v1
MODEL_NAME=openai/gpt-oss-120b
CORS_ORIGINS=http://localhost:3000,http://127.0.0.1:3000
NEXT_PUBLIC_API_URL=http://127.0.0.1:8000
```

### 2. Run the FastAPI Backend

**macOS / Linux**

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements-dev.txt
uvicorn main:app --reload --port 8000
```

**Windows PowerShell**

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements-dev.txt
uvicorn main:app --reload --port 8000
```

The API is available at `http://127.0.0.1:8000` with OpenAPI docs at `/docs`. Startup fails fast with a clear error if `GROQ_API_KEY` or `BASE_URL` is missing or invalid.

### 3. Run the Next.js Frontend

In a second terminal, from the repository root:

**macOS / Linux and Windows PowerShell**

```bash
npm ci
npm run dev
```

Open [http://localhost:3000](http://localhost:3000). The top-bar pill should switch to `FastAPI Connected · Groq · openai/gpt-oss-120b`. The frontend defaults to `http://127.0.0.1:8000`; set `NEXT_PUBLIC_API_URL` in `.env` if the backend runs elsewhere.

### 4. Opt-in Live Groq Smoke Test

The default test suite never calls Groq. To validate the full live `/chat` response shape, configure your real key in `.env` and opt in explicitly:

**macOS / Linux**

```bash
RUN_LIVE_GROQ=1 python -m pytest -q tests/test_live_groq.py
```

**Windows PowerShell**

```powershell
$env:RUN_LIVE_GROQ="1"; python -m pytest -q tests/test_live_groq.py; Remove-Item Env:RUN_LIVE_GROQ
```

Without `RUN_LIVE_GROQ=1` the test is skipped automatically, including in CI. The test reads credentials from local `.env` or the process environment and never embeds or prints keys.

## Environment Reference

Copy `.env.example` to `.env` in the repository root. Both services load from this shared file: FastAPI through `python-dotenv`, and Next.js through its built-in `.env` loader.

| Variable | Service | Required | Default | Purpose |
|---|---|---|---|---|
| `GROQ_API_KEY` | Backend | Yes | — | Groq API key from [console.groq.com/keys](https://console.groq.com/keys). Server-side only; never commit or expose it in the browser. |
| `BASE_URL` | Backend | Yes | — | OpenAI-compatible Groq endpoint, for example `https://api.groq.com/openai/v1`. |
| `MODEL_NAME` | Backend | No | `openai/gpt-oss-120b` | Groq chat model passed to the OpenAI-compatible endpoint. |
| `CORS_ORIGINS` | Backend | No | `http://localhost:3000,http://127.0.0.1:3000` | Comma-separated explicit browser origins. Wildcards and credential-bearing URLs are rejected. |
| `CHAT_API_KEY` | Backend | No | unset | When set (16+ characters), `/chat` requires a matching `X-API-Key` header. |
| `RATE_LIMIT_REQUESTS` | Backend | No | `20` | Maximum requests per client per window (`1–1000`). |
| `RATE_LIMIT_WINDOW_SECONDS` | Backend | No | `60` | Sliding-window length in seconds (`1–3600`). |
| `REQUEST_TIMEOUT_SECONDS` | Backend | No | `30` | Upstream agent timeout (`1–120`). Exceeding it returns `504`. |
| `NEXT_PUBLIC_API_URL` | Frontend | No | `http://127.0.0.1:8000` | Public base URL of the FastAPI backend, inlined into the client bundle at build time. |
| `NEXT_PUBLIC_CHAT_API_KEY` | Frontend | No | unset | Optional browser-side value sent as `X-API-Key`. `NEXT_PUBLIC_*` values are public in the bundle — use only a non-sensitive demo value behind TLS and rate limits. |

> **Provider note:** Groq periodically retires models. If `/chat` returns `502` with a `NotFoundError` in the server log, inspect available model IDs with `GET https://api.groq.com/openai/v1/models` and set `MODEL_NAME` to an available chat model. The default `openai/gpt-oss-120b` is live-verified.

## Production Deployment

### Deployment Matrix

| Component | Recommended platform | Build and start | Required production environment |
|---|---|---|---|
| **Frontend** | Vercel (live) | Install `npm ci`; build `npm run build`; platform-managed Next.js serving | `NEXT_PUBLIC_API_URL=https://<your-backend-domain>`; optional `NEXT_PUBLIC_CHAT_API_KEY` for non-sensitive demo keys only |
| **Backend** | Vercel FastAPI preset (live), or Render / Railway / Fly.io | Vercel installs `[project].dependencies` from `pyproject.toml` and auto-detects `app` in `main.py` (`api/index.py` re-exports the same app); other hosts: `pip install -r requirements.txt` then `uvicorn main:app --host 0.0.0.0 --port <platform-port>` | `GROQ_API_KEY` (secret), `BASE_URL=https://api.groq.com/openai/v1`, `MODEL_NAME=openai/gpt-oss-120b`, `CORS_ORIGINS=https://<your-frontend-domain>`; optional `CHAT_API_KEY`, rate-limit, and timeout variables |

### Vercel Deployment Notes

- **Two projects, one repository.** `nextjs-fastapi-ai-api` uses the FastAPI framework preset; `nextjs-fastapi-ai-starter` uses the Next.js preset. Both deploy from the repository root without a separate backend folder.
- **Keep Python dependencies in sync.** Because `pyproject.toml` is present, Vercel installs runtime packages from `[project].dependencies` there. Keep that pinned list aligned with `requirements.txt`, which remains the `pip`-based local and alternative-host install path.
- **Entrypoint compatibility.** Vercel's FastAPI preset discovers `app` in `main.py`; `api/index.py` re-exports the same object for `/api` entrypoint compatibility, while `uvicorn main:app --reload --port 8000` remains the local command.
- **Secrets never ship from the CLI.** `.vercelignore` excludes `.env`, `.env.*`, local dependency folders, caches, build artifacts, tests, scripts, and repository tooling from Vercel uploads. Runtime secrets are stored as Vercel project environment variables instead.
- **Live wiring.** The backend project sets `CORS_ORIGINS=https://nextjs-fastapi-ai-starter.vercel.app`; the frontend project sets `NEXT_PUBLIC_API_URL=https://nextjs-fastapi-ai-api.vercel.app`. `NEXT_PUBLIC_*` values are inlined at build time, so redeploy the frontend after changing them.

### Deployment Checklist

1. **Deploy the backend first** with `GROQ_API_KEY` stored in the platform's secret manager. Configure `/health` as the health-check path and confirm `GET /health` returns `provider: "groq"` and the expected model.
2. **Lock down CORS** by setting `CORS_ORIGINS` to the exact production frontend origin(s), such as `https://your-app.vercel.app`. Wildcards and credentialed origins are rejected at startup.
3. **Deploy the frontend** with `NEXT_PUBLIC_API_URL` pointing at the public HTTPS backend URL. `NEXT_PUBLIC_*` values are inlined at build time, so redeploy the frontend after changing them.
4. **Keep provider credentials server-side.** Store `GROQ_API_KEY` only as a backend secret (such as a Vercel Secret or your host's secret manager). Never place it in the frontend project, `NEXT_PUBLIC_*`, or any browser-accessible environment. If `CHAT_API_KEY` is enabled, pair it with `NEXT_PUBLIC_CHAT_API_KEY` only for non-sensitive demo protection, or add real user authentication at a gateway/proxy.
5. **Respect the in-memory limiter boundary.** Rate-limit counters live in process memory and are not shared across workers, regions, or serverless instances. Run one backend instance or add a shared limiter (for example Redis) before horizontal scaling.

## Verified Quality Gates

All gates below were run locally and in GitHub Actions against the current codebase.

| Gate | Command | Verified result |
|---|---|---|
| Repository hygiene | `python scripts/ci_hygiene.py` | **PASS** — 27 files checked: UTF-8 without BOM, LF endings, final newlines, no trailing whitespace, no forbidden paths, no secret-like literals |
| Python lint | `ruff check .` | **PASS** — all checks passed |
| Python formatting | `ruff format --check .` | **PASS** — 7 files already formatted |
| Strict type check | `mypy .` | **PASS** — strict mode, 6 source files, 0 issues |
| Backend tests | `python -m pytest -q` | **PASS** — 43 passed, 1 skipped (live smoke test skipped by default) |
| Live Groq smoke test | `RUN_LIVE_GROQ=1 python -m pytest -q tests/test_live_groq.py` | **PASS** — 1 passed in 6.41s against live Groq |
| Frontend lint | `npm run lint` | **PASS** — ESLint clean |
| TypeScript check | `npm run typecheck` | **PASS** — `tsc --noEmit` clean |
| Production build | `npm run build` | **PASS** — Next.js 16.5.3 production build, 3/3 static pages generated |
| Dependency audit | `npm audit` | **PASS** — 0 vulnerabilities |
| GitHub Actions CI | `.github/workflows/ci.yml` | **PASS** — 3/3 jobs green on `main` ([view workflow runs](https://github.com/Sohail-AI-Architect/nextjs-fastapi-ai-starter/actions/workflows/ci.yml)) |

### GitHub Actions CI Pipeline

| Job | What it enforces |
|---|---|
| **Repository hygiene** | `scripts/ci_hygiene.py` — encoding, line endings, whitespace, forbidden tracked paths, secret-pattern scan without echoing matches |
| **Static, lint & type checks** | Python 3.11 + Node 24: Ruff lint, Ruff format check, strict Mypy, ESLint, and TypeScript |
| **Backend tests & frontend build** | Python 3.11 + Node 24: `pytest` with a mocked runner (no live AI calls) and `npm run build` |

## Security Highlights

- **Secrets stay server-side** — only the backend uses `GROQ_API_KEY`; the browser never receives it.
- **Strict input contract** — `extra="forbid"`, trimmed `1–4000` character messages, and sanitized `422` responses.
- **Explicit CORS** — `CORS_ORIGINS` is validated at startup; `*` is rejected and credentials are disabled.
- **Abuse controls** — thread-safe sliding-window rate limiting per client IP, plus optional constant-time `X-API-Key` verification.
- **Graceful failure** — upstream exceptions map to sanitized `502`, timeouts to `504`, rate limits to `429` with `Retry-After`, and empty replies to `502` without leaking internals.
- **Hygiene enforced** — the repository gate rejects tracked `.env` files, dependency/build/cache directories, generated declarations, BOMs, CRLF, and secret-like literals.

## Repository Map

```text
.
├── api/
│   └── index.py             # re-exports the FastAPI app for /api entrypoint compatibility
├── app/
│   ├── globals.css          # #0B0E13 / #11151C / #38BDF8 editorial design system
│   ├── layout.tsx           # metadata + root layout
│   └── page.tsx             # chat UI + live status pill + API Inspector
├── scripts/
│   └── ci_hygiene.py        # repository + secret hygiene gate
├── tests/
│   ├── conftest.py          # placeholder test environment
│   ├── test_api.py          # API, metadata, validation, security tests
│   └── test_live_groq.py    # opt-in live Groq /chat smoke test (skipped by default)
├── .env.example             # placeholder configuration only
├── .github/workflows/ci.yml # 3-job CI pipeline
├── .vercelignore            # keeps .env, caches, tests, and tooling out of Vercel uploads
├── eslint.config.mjs        # Next.js flat ESLint config
├── main.py                  # FastAPI app, settings, Groq agent, rate limiter
├── package.json             # Next.js 16 / React 19 / TypeScript 5.9
├── pyproject.toml           # Vercel runtime dependencies + Ruff, Mypy, Pytest config
├── requirements.txt         # pinned runtime dependencies for pip-based hosts and local setup
└── requirements-dev.txt     # pinned development/test dependencies
```

## Honest Limitations

This is a hardened **starter and reference architecture**, not a complete multi-tenant SaaS product. Known limits are documented openly:

- **Stateless conversations** — chat history and inspector payloads exist only in the browser tab; nothing is persisted server-side, and there is no streaming or conversation memory across requests. Avoid entering sensitive data in prompts.
- **In-process rate limiting** — counters live in process memory, reset on restarts or cold starts, and are not shared across workers, serverless instances, or regions. On Vercel, each warm function instance enforces its own limit. Use Redis or an edge/gateway limiter for horizontal scale.
- **Single optional shared key** — `CHAT_API_KEY` is not per-user authentication, sessions, authorization, or billing. Add real identity (OAuth/JWT) before exposing paid or private usage.
- **Provider dependency** — availability, quotas, model behavior, and model lifetimes depend on Groq and the configured `BASE_URL` / `MODEL_NAME`.
- **Public frontend variables** — `NEXT_PUBLIC_*` values are visible in the bundle by design; never put privileged secrets there.

## Roadmap

- **Streaming responses via SSE** for token-by-token chat output and live inspection.
- **Persistent conversation store** for server-side history and opt-in memory.
- **Redis-backed distributed rate limiting** for multi-instance deployments.
- **Docker Compose** local stack for one-command backend + frontend development.
- **Richer inspector history** with request timelines and exportable traces.
- **Observability hooks** for structured logs, metrics, and tracing, plus production authentication examples.

## License

Released under the [MIT License](LICENSE) © 2026 Sohail Nawaz.
