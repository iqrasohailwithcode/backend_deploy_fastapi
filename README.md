<div align="center">

# Next.js + FastAPI AI Starter

**A production-hardened full-stack AI chat starter — handcrafted Next.js App Router UI, typed FastAPI backend, OpenAI Agents SDK, and Gemini.**

[![CI](https://github.com/Sohail-AI-Architect/nextjs-fastapi-ai-starter/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/Sohail-AI-Architect/nextjs-fastapi-ai-starter/actions/workflows/ci.yml)
[![Next.js](https://img.shields.io/badge/Next.js-16.5-000000?logo=nextdotjs&logoColor=white)](https://nextjs.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.168-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![OpenAI Agents](https://img.shields.io/badge/OpenAI_Agents_SDK-0.30-412991?logo=openai&logoColor=white)](https://openai.github.io/openai-agents-python/)
[![Gemini](https://img.shields.io/badge/Gemini-2.5_Flash-4285F4?logo=googlegemini&logoColor=white)](https://ai.google.dev/)
[![License: MIT](https://img.shields.io/badge/License-MIT-e7c680.svg)](LICENSE)

<br />

A clean starting point for shipping an AI product on a modern TypeScript + Python stack — strict validation, explicit CORS, per-client rate limiting, optional API-key protection, sanitized errors, and a 3-job CI pipeline included from day one.

</div>

---

## Why this starter

Most AI demos stop at a single happy-path request. This repository starts where production begins:

- **Typed end to end** — Pydantic v2 request/response models, strict TypeScript, ESLint flat config, Ruff, and strict Mypy.
- **Safe by default** — trimmed `1–4000` character prompts, `extra="forbid"`, explicit CORS origins (no wildcard + credentials), in-memory sliding-window rate limiting, optional `X-API-Key` protection, upstream timeouts, and sanitized error responses.
- **A real interface** — a handcrafted dark editorial Next.js App Router UI with empty state, prompt suggestions, message history, loading state, error banner, character counter, Enter-to-send, and Shift+Enter newlines.
- **Ready for CI** — repository hygiene, static/lint/type checks, backend tests, and a production frontend build run automatically on every push and pull request.
- **No secrets in git** — credentials are read from `.env` at runtime; `.env.example` contains placeholders only and a hygiene gate scans for accidental commits.

## Architecture

```mermaid
flowchart LR
    Browser["Browser<br/>Next.js App Router UI"] -->|"POST /chat"| API["FastAPI Backend<br/>Validation · CORS · Rate limit"]
    API -->|"X-API-Key if configured"| Guard["API Key Guard<br/>Constant-time check"]
    Guard -->|"1-4000 chars"| Agent["OpenAI Agents SDK<br/>Python Assistant"]
    Agent -->|"Chat Completions"| Model["Gemini 2.5 Flash<br/>Google AI endpoint"]
    API -->|"GET /health"| Health["Health check"]
    API -->|"Safe failures"| Errors["Sanitized errors<br/>401 / 422 / 429 / 502 / 504"]
```

The browser calls the FastAPI service directly at `NEXT_PUBLIC_API_URL` (default `http://127.0.0.1:8000`). FastAPI validates the request, applies CORS and rate limits, optionally checks `X-API-Key`, and runs the OpenAI Agents SDK agent against Gemini's OpenAI-compatible Chat Completions endpoint. Upstream failures never leak provider details to the browser.

## API reference

| Method | Path | Auth | Request body | Success response | Error responses |
|---|---|---|---|---|---|
| `GET` | `/` | None | — | `200 {"message": "Hello from Sohail!"}` | — |
| `GET` | `/health` | None | — | `200 {"status": "ok"}` | — |
| `POST` | `/chat` | Optional `X-API-Key` when `CHAT_API_KEY` is set | `{"message": "Your Python question"}` | `200 {"response": "..."}` | `401` invalid/missing API key · `422` validation error · `429` rate limit · `502` provider error/empty reply · `504` provider timeout |

### Request and response rules

- `message` is required, trimmed, and must be **1–4000 characters** after trimming.
- Unknown fields are rejected with `422` because `ChatRequest` uses `extra="forbid"`.
- Validation errors return sanitized JSON (`type`, `loc`, `msg` only — inputs are not echoed).
- `401`/`429`/`502`/`504` use `{"detail": "message"}`. `429` includes `Retry-After`; `401` includes `WWW-Authenticate: ApiKey` when an API key is configured.
- Rate limiting defaults to **20 requests per 60 seconds per client IP** and can be tuned with environment variables.

### Example requests

```bash
curl http://127.0.0.1:8000/health

curl -X POST http://127.0.0.1:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "Explain Python decorators with a short example."}'

# Only needed when CHAT_API_KEY is configured:
curl -X POST http://127.0.0.1:8000/chat \
  -H "Content-Type: application/json" \
  -H "X-API-Key: <your-chat-api-key>" \
  -d '{"message": "What is a context manager?"}'
```

Interactive OpenAPI docs are available at `http://127.0.0.1:8000/docs` while the backend is running.

## Environment variables

Copy `.env.example` to `.env` in the repository root. Both services load from this shared file: FastAPI through `python-dotenv`, and Next.js through its built-in `.env` loader.

| Variable | Service | Required | Default | Purpose |
|---|---|---|---|---|
| `GEMINI_API_KEY` | Backend | Yes | — | Google AI Studio / Gemini API key. Never commit or expose it in the browser. |
| `BASE_URL` | Backend | Yes | — | OpenAI-compatible Gemini endpoint, typically `https://generativelanguage.googleapis.com/v1beta/openai/`. |
| `MODEL_NAME` | Backend | No | `gemini-2.5-flash` | Model name passed to the OpenAI-compatible endpoint. |
| `CORS_ORIGINS` | Backend | No | `http://localhost:3000,http://127.0.0.1:3000` | Comma-separated explicit browser origins. Wildcards and credential-bearing URLs are rejected. |
| `CHAT_API_KEY` | Backend | No | unset | When set (16+ characters), `/chat` requires a matching `X-API-Key` header. |
| `RATE_LIMIT_REQUESTS` | Backend | No | `20` | Maximum requests per client per window (`1–1000`). |
| `RATE_LIMIT_WINDOW_SECONDS` | Backend | No | `60` | Sliding-window length in seconds (`1–3600`). |
| `REQUEST_TIMEOUT_SECONDS` | Backend | No | `30` | Upstream agent timeout (`1–120`). Exceeding it returns `504`. |
| `NEXT_PUBLIC_API_URL` | Frontend | No | `http://127.0.0.1:8000` | Public base URL of the FastAPI backend, inlined at build time. |
| `NEXT_PUBLIC_CHAT_API_KEY` | Frontend | No | unset | Optional browser-side value sent as `X-API-Key`. `NEXT_PUBLIC_*` values are visible in the bundle — use only a non-sensitive demo value behind TLS and rate limits. |

## Quick start

### Prerequisites

- **Python 3.11+**
- **Node.js 20.9+** (Node 24 LTS recommended)
- A **Gemini API key** from [Google AI Studio](https://aistudio.google.com/apikey)

### 1. Clone and configure

```bash
git clone https://github.com/Sohail-AI-Architect/nextjs-fastapi-ai-starter.git
cd nextjs-fastapi-ai-starter

cp .env.example .env
# Edit .env and set GEMINI_API_KEY to your real key.
```

### 2. Run the FastAPI backend

```bash
python -m venv .venv
source .venv/bin/activate          # Windows PowerShell: .\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
uvicorn main:app --reload --port 8000
```

The API is now at `http://127.0.0.1:8000`, with OpenAPI docs at `/docs`. If `GEMINI_API_KEY` or `BASE_URL` is missing or invalid, startup fails immediately with a clear configuration error.

### 3. Run the Next.js frontend

In a second terminal, from the repository root:

```bash
npm ci
npm run dev
```

Open [http://localhost:3000](http://localhost:3000) and start chatting. The frontend defaults to `http://127.0.0.1:8000`; set `NEXT_PUBLIC_API_URL` in `.env` if your backend runs elsewhere.

## Quality gates

Run the same checks that CI runs:

```bash
python scripts/ci_hygiene.py      # UTF-8, LF, whitespace, secrets, forbidden paths
ruff check .                      # Python lint
ruff format --check .             # Python formatting
mypy .                            # strict Python type check
python -m pytest -q               # backend contract and security tests
npm run lint                      # ESLint flat config
npm run typecheck                 # tsc --noEmit
npm run build                     # production Next.js build
npm audit --omit=dev              # production dependency audit
```

### CI pipeline (3 jobs)

| Job | What it verifies |
|---|---|
| **Repository hygiene** | Runs `python scripts/ci_hygiene.py` — UTF-8 without BOM, LF endings, final newline, no trailing whitespace, no conflict markers, no committed env/build/cache paths, and a secret-pattern scan that never prints matched values. |
| **Static, lint & type checks** | Python 3.11 + Node 24: Ruff lint, Ruff format check, strict Mypy, ESLint, and TypeScript. |
| **Backend tests & frontend build** | Python 3.11 + Node 24: `python -m pytest -q` with a mocked agent runner (no live AI calls) and `npm run build`. |

## Security highlights

- **Secrets stay server-side** — only `GEMINI_API_KEY` on the backend talks to the provider; the browser never receives it.
- **Strict input contract** — `extra="forbid"`, trimmed `1–4000` character messages, and sanitized `422` responses.
- **Explicit CORS** — `CORS_ORIGINS` is validated at startup; `*` is rejected and credentials are disabled.
- **Abuse controls** — thread-safe in-memory sliding-window rate limit per client IP, plus optional constant-time `X-API-Key` verification.
- **Graceful failure** — upstream exceptions map to `502`, timeouts to `504`, rate limits to `429` with `Retry-After`, and empty replies to `502` without leaking internal details.
- **Hygiene enforced** — the repository gate rejects tracked `.env` files, dependency/build/cache directories, generated declarations, BOMs, CRLF, and secret-like literals.

## Project structure

```text
.
├── app/
│   ├── globals.css          # dark editorial design system
│   ├── layout.tsx           # metadata + root layout
│   └── page.tsx             # chat UI client component
├── scripts/
│   └── ci_hygiene.py        # repository + secret hygiene gate
├── tests/
│   ├── conftest.py          # placeholder test environment
│   └── test_api.py          # API, validation, security, rate-limit tests
├── .env.example             # placeholder configuration only
├── .github/workflows/ci.yml # 3-job CI pipeline
├── eslint.config.mjs        # Next.js flat ESLint config
├── main.py                  # FastAPI app, settings, agent, rate limiter
├── package.json             # Next.js 16 / React 19 / TypeScript 5.9
├── pyproject.toml           # Ruff, Mypy, Pytest configuration
├── requirements.txt         # pinned runtime dependencies
└── requirements-dev.txt     # pinned development/test dependencies
```

## Limitations and roadmap

This is a hardened **starter**, not a complete multi-tenant product. Known limits, documented honestly:

- Rate-limit counters live in process memory; they reset on restart and are not shared across multiple workers or regions. Use Redis or your gateway's limiter for horizontal scaling.
- `CHAT_API_KEY` is a single optional shared key, not per-user authentication, sessions, or billing. Add real identity (OAuth/JWT) before exposing paid usage.
- Chat history exists only in the browser tab; nothing is persisted server-side and there is no streaming or conversation memory across requests.
- Provider availability, quotas, and model behavior depend on Gemini and the configured `BASE_URL`.
- `NEXT_PUBLIC_*` variables are public by design; never put a privileged key there.

Planned improvements: streaming responses, server-side conversation memory, Docker Compose, Redis-backed rate limiting, observability hooks, and deployment guides for Vercel + Fly.io/Render.

## License

Licensed under the [MIT License](LICENSE) © 2026 Sohail Nawaz.
