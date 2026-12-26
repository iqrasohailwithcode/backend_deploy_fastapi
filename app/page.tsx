"use client";

import {
  useCallback,
  useEffect,
  useRef,
  useState,
  type FormEvent,
  type KeyboardEvent,
} from "react";

type ChatRole = "user" | "assistant";
type InspectorTab = "request" | "response";
type HealthState = "checking" | "online" | "offline";
type StatusTone = "idle" | "success" | "warn" | "danger";

interface ChatMessage {
  id: string;
  role: ChatRole;
  content: string;
  latencyMs?: number;
  statusLabel?: string;
}

interface ApiExchange {
  request: unknown;
  response: unknown;
  statusCode: number | null;
  statusLabel: string;
  latencyMs: number;
}

interface HealthResult {
  online: boolean;
  model?: string;
}

const MAX_MESSAGE_LENGTH = 4000;
const DEFAULT_MODEL = "llama-3.3-70b-versatile";
const HEALTH_TIMEOUT_MS = 5000;
const API_BASE_URL = (
  process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000"
).replace(/\/+$/, "");
const OPTIONAL_API_KEY = process.env.NEXT_PUBLIC_CHAT_API_KEY?.trim();

const PLACEHOLDER_JSON =
  '{\n  "hint": "Send a prompt to inspect the live request and response."\n}';

const SUGGESTIONS = [
  "Explain Python decorators with a short example.",
  "How do async functions work in FastAPI?",
  "Show a clean pattern for Pydantic v2 validation.",
];

const STATUS_TEXT_BY_CODE: Record<number, string> = {
  200: "OK",
  400: "Bad Request",
  401: "Unauthorized",
  404: "Not Found",
  422: "Unprocessable Entity",
  429: "Too Many Requests",
  500: "Internal Server Error",
  502: "Bad Gateway",
  504: "Gateway Timeout",
};

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function extractAnswer(payload: unknown): string | null {
  if (
    isRecord(payload) &&
    typeof payload.response === "string" &&
    payload.response.trim().length > 0
  ) {
    return payload.response.trim();
  }
  return null;
}

function extractLatencyMs(payload: unknown): number | null {
  if (
    isRecord(payload) &&
    typeof payload.latency_ms === "number" &&
    Number.isFinite(payload.latency_ms) &&
    payload.latency_ms >= 0
  ) {
    return Math.round(payload.latency_ms);
  }
  return null;
}

function extractErrorMessage(payload: unknown, statusCode: number): string {
  if (isRecord(payload)) {
    const detail = payload.detail;
    if (typeof detail === "string" && detail.trim().length > 0) {
      return detail;
    }
    if (Array.isArray(detail)) {
      const first: unknown = detail[0];
      if (isRecord(first) && typeof first.msg === "string" && first.msg.trim().length > 0) {
        return first.msg;
      }
    }
  }
  if (statusCode === 401) {
    return "This assistant requires an API key. Check NEXT_PUBLIC_CHAT_API_KEY.";
  }
  if (statusCode === 429) {
    return "Too many requests right now. Please wait a moment and try again.";
  }
  return `The assistant could not answer (HTTP ${statusCode}). Please try again.`;
}

function formatStatusLabel(statusCode: number, statusText: string): string {
  const text = statusText.trim() || STATUS_TEXT_BY_CODE[statusCode] || "";
  return text ? `${statusCode} ${text}` : String(statusCode);
}

function formatJson(value: unknown): string {
  try {
    return JSON.stringify(value, null, 2) ?? "null";
  } catch {
    return String(value);
  }
}

function getStatusTone(statusCode: number | null): StatusTone {
  if (statusCode === null) {
    return "idle";
  }
  if (statusCode >= 200 && statusCode < 300) {
    return "success";
  }
  if (statusCode >= 400 && statusCode < 500) {
    return "warn";
  }
  return "danger";
}

function getExchangeTone(exchange: ApiExchange | null): StatusTone {
  if (!exchange) {
    return "idle";
  }
  if (exchange.statusCode === null) {
    return "danger";
  }
  return getStatusTone(exchange.statusCode);
}

function createMessageId(): string {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return crypto.randomUUID();
  }
  return `${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
}

function nowMs(): number {
  return performance.now();
}

function elapsedMs(startedAt: number): number {
  return Math.max(0, Math.round(nowMs() - startedAt));
}

async function fetchHealthStatus(signal: AbortSignal): Promise<HealthResult> {
  try {
    const response = await fetch(`${API_BASE_URL}/health`, {
      method: "GET",
      headers: { Accept: "application/json" },
      cache: "no-store",
      signal,
    });
    const payload: unknown = await response.json().catch(() => null);
    const model =
      isRecord(payload) && typeof payload.model === "string" ? payload.model.trim() : "";
    if (response.ok && isRecord(payload) && payload.status === "ok" && model.length > 0) {
      return { online: true, model };
    }
    return { online: false };
  } catch {
    return { online: false };
  }
}

async function copyToClipboard(text: string): Promise<boolean> {
  if (typeof navigator !== "undefined" && navigator.clipboard?.writeText) {
    try {
      await navigator.clipboard.writeText(text);
      return true;
    } catch {
      // Fall through to the legacy selection-based copy below.
    }
  }
  if (typeof document === "undefined") {
    return false;
  }
  const textarea = document.createElement("textarea");
  textarea.value = text;
  textarea.setAttribute("readonly", "");
  textarea.style.position = "fixed";
  textarea.style.opacity = "0";
  document.body.appendChild(textarea);
  textarea.select();
  let copied = false;
  try {
    copied = document.execCommand("copy");
  } catch {
    copied = false;
  }
  document.body.removeChild(textarea);
  return copied;
}

export default function HomePage() {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [healthState, setHealthState] = useState<HealthState>("checking");
  const [healthModel, setHealthModel] = useState(DEFAULT_MODEL);
  const [lastExchange, setLastExchange] = useState<ApiExchange | null>(null);
  const [inspectorTab, setInspectorTab] = useState<InspectorTab>("request");
  const [inspectorOpen, setInspectorOpen] = useState(true);
  const [copiedTab, setCopiedTab] = useState<InspectorTab | null>(null);
  const activeRequestRef = useRef<AbortController | null>(null);
  const healthControllerRef = useRef<AbortController | null>(null);
  const healthTimeoutRef = useRef<number | null>(null);
  const copyResetTimerRef = useRef<number | null>(null);
  const scrollAnchorRef = useRef<HTMLDivElement | null>(null);

  const refreshHealth = useCallback(() => {
    healthControllerRef.current?.abort();
    if (healthTimeoutRef.current !== null) {
      window.clearTimeout(healthTimeoutRef.current);
    }
    const controller = new AbortController();
    healthControllerRef.current = controller;
    healthTimeoutRef.current = window.setTimeout(() => controller.abort(), HEALTH_TIMEOUT_MS);
    void fetchHealthStatus(controller.signal).then((result) => {
      if (healthControllerRef.current !== controller) {
        return;
      }
      if (healthTimeoutRef.current !== null) {
        window.clearTimeout(healthTimeoutRef.current);
        healthTimeoutRef.current = null;
      }
      healthControllerRef.current = null;
      if (result.online && result.model) {
        setHealthModel(result.model);
        setHealthState("online");
      } else {
        setHealthState("offline");
      }
    });
  }, []);

  useEffect(() => {
    refreshHealth();
    return () => {
      healthControllerRef.current?.abort();
      healthControllerRef.current = null;
      if (healthTimeoutRef.current !== null) {
        window.clearTimeout(healthTimeoutRef.current);
        healthTimeoutRef.current = null;
      }
    };
  }, [refreshHealth]);

  useEffect(() => {
    return () => {
      activeRequestRef.current?.abort();
      activeRequestRef.current = null;
      if (copyResetTimerRef.current !== null) {
        window.clearTimeout(copyResetTimerRef.current);
        copyResetTimerRef.current = null;
      }
    };
  }, []);

  useEffect(() => {
    scrollAnchorRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages, isLoading]);

  function handleRefreshHealth() {
    setHealthState("checking");
    refreshHealth();
  }

  async function sendMessage(rawText: string) {
    const messageText = rawText.trim();
    if (!messageText || activeRequestRef.current) {
      return;
    }

    const requestBody = { message: messageText };
    const controller = new AbortController();
    activeRequestRef.current = controller;
    setError(null);
    setIsLoading(true);
    setMessages((previous) => [
      ...previous,
      { id: createMessageId(), role: "user", content: messageText },
    ]);
    setInput("");
    const startedAt = nowMs();
    let exchangeRecorded = false;

    try {
      const headers: Record<string, string> = {
        "Content-Type": "application/json",
      };
      if (OPTIONAL_API_KEY) {
        headers["X-API-Key"] = OPTIONAL_API_KEY;
      }

      const response = await fetch(`${API_BASE_URL}/chat`, {
        method: "POST",
        headers,
        body: JSON.stringify(requestBody),
        signal: controller.signal,
      });
      const payload: unknown = await response.json().catch(() => null);
      const roundTripMs = elapsedMs(startedAt);
      const statusLabel = formatStatusLabel(response.status, response.statusText);
      setLastExchange({
        request: requestBody,
        response: payload ?? { error: "Response body was empty or not valid JSON." },
        statusCode: response.status,
        statusLabel,
        latencyMs: roundTripMs,
      });
      exchangeRecorded = true;

      if (!response.ok) {
        throw new Error(extractErrorMessage(payload, response.status));
      }

      const answer = extractAnswer(payload);
      if (!answer) {
        throw new Error("The assistant returned an empty response. Please try again.");
      }

      setMessages((previous) => [
        ...previous,
        {
          id: createMessageId(),
          role: "assistant",
          content: answer,
          latencyMs: extractLatencyMs(payload) ?? roundTripMs,
          statusLabel,
        },
      ]);
    } catch (caughtError: unknown) {
      if (caughtError instanceof DOMException && caughtError.name === "AbortError") {
        return;
      }
      const errorMessage =
        caughtError instanceof Error
          ? caughtError.message
          : "Unable to reach the assistant. Check that the FastAPI backend is running.";
      if (!exchangeRecorded) {
        setLastExchange({
          request: requestBody,
          response: { error: errorMessage },
          statusCode: null,
          statusLabel: "Network error",
          latencyMs: elapsedMs(startedAt),
        });
      }
      setError(errorMessage);
    } finally {
      if (activeRequestRef.current === controller) {
        activeRequestRef.current = null;
        setIsLoading(false);
      }
    }
  }

  async function handleCopy() {
    if (!lastExchange) {
      return;
    }
    const text =
      inspectorTab === "request"
        ? formatJson(lastExchange.request)
        : formatJson(lastExchange.response);
    const copied = await copyToClipboard(text);
    if (!copied) {
      setError("Copy failed. Select the JSON manually to copy it.");
      return;
    }
    setCopiedTab(inspectorTab);
    if (copyResetTimerRef.current !== null) {
      window.clearTimeout(copyResetTimerRef.current);
    }
    copyResetTimerRef.current = window.setTimeout(() => {
      setCopiedTab(null);
      copyResetTimerRef.current = null;
    }, 1800);
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void sendMessage(input);
  }

  function handleKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.nativeEvent.isComposing) {
      return;
    }
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      if (input.trim().length > 0) {
        void sendMessage(input);
      }
    }
  }

  const canSend = input.trim().length > 0 && !isLoading;
  const healthTitle =
    healthState === "online"
      ? "FastAPI Connected"
      : healthState === "offline"
        ? "Backend Offline"
        : "Checking FastAPI";
  const exchangeTone = getExchangeTone(lastExchange);
  const activeJson = lastExchange
    ? formatJson(inspectorTab === "request" ? lastExchange.request : lastExchange.response)
    : PLACEHOLDER_JSON;

  return (
    <main className="shell">
      <div className="ambient ambient-one" aria-hidden="true" />
      <div className="ambient ambient-two" aria-hidden="true" />

      <header className="topbar">
        <div className="brand">
          <span className="brand-mark" aria-hidden="true">
            N×F
          </span>
          <span className="brand-name">
            Next <span className="brand-separator">×</span> FastAPI
          </span>
        </div>
        <div className="topbar-status">
          <div
            className={`status-pill is-${healthState}`}
            role="status"
            aria-live="polite"
          >
            <span className="status-dot" aria-hidden="true" />
            <span className="status-copy">
              <strong className="status-title">{healthTitle}</strong>
              <span className="status-sep" aria-hidden="true">
                ·
              </span>
              <span className="status-provider">
                <span className="status-provider-name">Groq</span> · {healthModel}
              </span>
            </span>
          </div>
          <button
            type="button"
            className="refresh-button"
            onClick={handleRefreshHealth}
            disabled={healthState === "checking"}
            aria-label="Refresh backend health"
          >
            <span
              className={
                healthState === "checking" ? "refresh-glyph is-spinning" : "refresh-glyph"
              }
              aria-hidden="true"
            >
              ↻
            </span>
            Refresh
          </button>
        </div>
      </header>

      <section className="hero">
        <div className="hero-copy">
          <p className="eyebrow">Full-stack AI starter — 001</p>
          <h1>
            Two frameworks.
            <br />
            <em>One calm conversation.</em>
          </h1>
          <p className="lede">
            A clean bridge between a handcrafted Next.js interface and a hardened
            FastAPI agent powered by the OpenAI Agents SDK and Groq&apos;s Llama 3.3
            70B. Typed end to end, instrumented with a live inspector, ready for your
            next idea.
          </p>
        </div>

        <div className="hero-notes" aria-label="Starter highlights">
          <div className="note">
            <span className="note-index">01</span>
            <div>
              <strong>Strict by default</strong>
              <p>Trimmed 1–4000 character prompts, extra fields rejected, sanitized errors.</p>
            </div>
          </div>
          <div className="note">
            <span className="note-index">02</span>
            <div>
              <strong>Guardrails included</strong>
              <p>Per-client rate limits, explicit CORS allowlist, optional API-key check.</p>
            </div>
          </div>
          <div className="note">
            <span className="note-index">03</span>
            <div>
              <strong>Inspector built in</strong>
              <p>Watch health, HTTP status, round-trip latency and wire JSON update live.</p>
            </div>
          </div>
        </div>
      </section>

      <section className="workspace" aria-label="Assistant workspace">
        <div className="chat-card">
          <div className="chat-head">
            <div>
              <p className="chat-kicker">Live workspace</p>
              <h2>Python Assistant</h2>
            </div>
            <div className="chat-head-chips">
              <span className="model-chip">
                <span className="model-chip-dot" aria-hidden="true" />
                Groq · {healthModel}
              </span>
              <code className="endpoint-chip">
                <span>POST</span> /chat
              </code>
            </div>
          </div>

          <div className="chat-body" aria-live="polite">
            {messages.length === 0 && !isLoading ? (
              <div className="empty-state">
                <span className="empty-glyph" aria-hidden="true">
                  ✦
                </span>
                <h3>Start with a Python question.</h3>
                <p>
                  The assistant answers through your FastAPI backend on Groq. Conversations
                  stay in this tab and are never stored on the server.
                </p>
                <div className="suggestion-grid">
                  {SUGGESTIONS.map((suggestion) => (
                    <button
                      key={suggestion}
                      type="button"
                      className="suggestion"
                      onClick={() => void sendMessage(suggestion)}
                      disabled={isLoading}
                    >
                      <span>{suggestion}</span>
                      <span aria-hidden="true">↗</span>
                    </button>
                  ))}
                </div>
              </div>
            ) : (
              <div className="message-list">
                {messages.map((message) => (
                  <article
                    key={message.id}
                    className={`message message-${message.role}`}
                  >
                    <span className="message-role">
                      {message.role === "user" ? "You" : "Python Assistant"}
                    </span>
                    <div className="bubble">{message.content}</div>
                    {message.role === "assistant" && message.statusLabel ? (
                      <div className="message-meta">
                        <span className="latency-badge">
                          {typeof message.latencyMs === "number"
                            ? `${message.latencyMs}ms`
                            : "—"}
                          {" · "}
                          {message.statusLabel}
                        </span>
                      </div>
                    ) : null}
                  </article>
                ))}
                {isLoading ? (
                  <div className="message message-assistant" aria-label="Assistant is thinking">
                    <span className="message-role">Python Assistant</span>
                    <div className="bubble bubble-thinking">
                      <span className="thinking-dot" />
                      <span className="thinking-dot" />
                      <span className="thinking-dot" />
                    </div>
                  </div>
                ) : null}
              </div>
            )}
            <div ref={scrollAnchorRef} />
          </div>

          {error ? (
            <div className="error-banner" role="alert">
              <span>{error}</span>
              <button
                type="button"
                className="error-dismiss"
                onClick={() => setError(null)}
                aria-label="Dismiss error"
              >
                &times;
              </button>
            </div>
          ) : null}

          <form className="composer" onSubmit={handleSubmit}>
            <label className="sr-only" htmlFor="chat-input">
              Ask a Python question
            </label>
            <textarea
              id="chat-input"
              value={input}
              onChange={(event) => setInput(event.target.value)}
              onKeyDown={handleKeyDown}
              maxLength={MAX_MESSAGE_LENGTH}
              placeholder="Ask about decorators, async Python, FastAPI, typing…"
              rows={3}
              spellCheck={false}
              aria-describedby="composer-hint"
            />
            <div className="composer-foot">
              <span id="composer-hint" className="composer-hint">
                <kbd>Enter</kbd> to send · <kbd>Shift</kbd> + <kbd>Enter</kbd> for a new line
              </span>
              <div className="composer-actions">
                <span className="char-count">
                  {input.length}/{MAX_MESSAGE_LENGTH}
                </span>
                <button type="submit" className="send-button" disabled={!canSend}>
                  {isLoading ? "Thinking" : "Send"}
                  <span aria-hidden="true">↗</span>
                </button>
              </div>
            </div>
          </form>
        </div>

        <aside
          className={`inspector-panel${inspectorOpen ? "" : " is-collapsed"}`}
          aria-label="Live FastAPI inspector"
        >
          <div className="inspector-head">
            <div>
              <p className="inspector-kicker">Live wire</p>
              <h2>API Inspector</h2>
            </div>
            <button
              type="button"
              className="inspector-toggle"
              onClick={() => setInspectorOpen((open) => !open)}
              aria-expanded={inspectorOpen}
              aria-controls="api-inspector-body"
            >
              <span>{inspectorOpen ? "Collapse" : "Expand"}</span>
              <span
                className={inspectorOpen ? "toggle-chevron is-open" : "toggle-chevron"}
                aria-hidden="true"
              >
                ⌄
              </span>
            </button>
          </div>

          {inspectorOpen ? (
            <div id="api-inspector-body" className="inspector-body">
              <div className="inspector-endpoint-row">
                <code className="endpoint-chip">
                  <span>POST</span> /chat
                </code>
                <span className={`wire-status tone-${exchangeTone}`}>
                  {lastExchange ? lastExchange.statusLabel : "Idle"}
                </span>
              </div>

              <div className="inspector-metrics">
                <div className="metric-tile">
                  <span className="metric-label">Last status</span>
                  <strong className="metric-value">
                    {lastExchange ? lastExchange.statusLabel : "—"}
                  </strong>
                </div>
                <div className="metric-tile">
                  <span className="metric-label">Round-trip</span>
                  <strong className="metric-value">
                    {lastExchange ? `${lastExchange.latencyMs} ms` : "—"}
                  </strong>
                </div>
              </div>

              <div className="json-card">
                <div className="json-toolbar">
                  <div
                    className="json-tabs"
                    role="tablist"
                    aria-label="Inspect request or response payload"
                  >
                    <button
                      type="button"
                      role="tab"
                      aria-selected={inspectorTab === "request"}
                      aria-controls="inspector-json-panel"
                      className={
                        inspectorTab === "request" ? "json-tab is-active" : "json-tab"
                      }
                      onClick={() => setInspectorTab("request")}
                    >
                      Request
                    </button>
                    <button
                      type="button"
                      role="tab"
                      aria-selected={inspectorTab === "response"}
                      aria-controls="inspector-json-panel"
                      className={
                        inspectorTab === "response" ? "json-tab is-active" : "json-tab"
                      }
                      onClick={() => setInspectorTab("response")}
                    >
                      Response
                    </button>
                  </div>
                  <button
                    type="button"
                    className={
                      copiedTab === inspectorTab ? "copy-button is-copied" : "copy-button"
                    }
                    onClick={() => void handleCopy()}
                    disabled={!lastExchange}
                  >
                    {copiedTab === inspectorTab ? "Copied ✓" : "Copy"}
                  </button>
                </div>
                <pre
                  id="inspector-json-panel"
                  role="tabpanel"
                  aria-label={`Formatted ${inspectorTab} JSON`}
                  className="json-viewer"
                  tabIndex={0}
                >
                  <code>{activeJson}</code>
                </pre>
              </div>

              <div className="inspector-foot">
                <p>
                  Round-trip latency is measured in your browser. API keys are never shown
                  here.
                </p>
                <code className="inspector-base">{API_BASE_URL}/chat</code>
              </div>
            </div>
          ) : null}
        </aside>
      </section>

      <footer className="footer">
        <span>Next.js + FastAPI AI Starter</span>
        <span>MIT · Built by Sohail Nawaz</span>
      </footer>
    </main>
  );
}
