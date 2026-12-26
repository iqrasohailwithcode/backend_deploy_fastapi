"use client";

import {
  useEffect,
  useRef,
  useState,
  type FormEvent,
  type KeyboardEvent,
} from "react";

type ChatRole = "user" | "assistant";

interface ChatMessage {
  id: string;
  role: ChatRole;
  content: string;
}

const MAX_MESSAGE_LENGTH = 4000;
const API_BASE_URL = (
  process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000"
).replace(/\/+$/, "");
const OPTIONAL_API_KEY = process.env.NEXT_PUBLIC_CHAT_API_KEY?.trim();

const SUGGESTIONS = [
  "Explain Python decorators with a short example.",
  "How do async functions work in FastAPI?",
  "Show a clean pattern for Pydantic v2 validation.",
];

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

function createMessageId(): string {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return crypto.randomUUID();
  }
  return `${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
}

export default function HomePage() {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const activeRequestRef = useRef<AbortController | null>(null);
  const scrollAnchorRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    return () => {
      activeRequestRef.current?.abort();
      activeRequestRef.current = null;
    };
  }, []);

  useEffect(() => {
    scrollAnchorRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages, isLoading]);

  async function sendMessage(rawText: string) {
    const messageText = rawText.trim();
    if (!messageText || activeRequestRef.current) {
      return;
    }

    const controller = new AbortController();
    activeRequestRef.current = controller;
    setError(null);
    setIsLoading(true);
    setMessages((previous) => [
      ...previous,
      { id: createMessageId(), role: "user", content: messageText },
    ]);
    setInput("");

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
        body: JSON.stringify({ message: messageText }),
        signal: controller.signal,
      });
      const payload: unknown = await response.json().catch(() => null);

      if (!response.ok) {
        throw new Error(extractErrorMessage(payload, response.status));
      }

      const answer = extractAnswer(payload);
      if (!answer) {
        throw new Error("The assistant returned an empty response. Please try again.");
      }

      setMessages((previous) => [
        ...previous,
        { id: createMessageId(), role: "assistant", content: answer },
      ]);
    } catch (caughtError: unknown) {
      if (caughtError instanceof DOMException && caughtError.name === "AbortError") {
        return;
      }
      setError(
        caughtError instanceof Error
          ? caughtError.message
          : "Unable to reach the assistant. Check that the FastAPI backend is running.",
      );
    } finally {
      if (activeRequestRef.current === controller) {
        activeRequestRef.current = null;
        setIsLoading(false);
      }
    }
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
        <span className="status-pill">
          <span className="status-dot" aria-hidden="true" />
          AI Starter · v1.0
        </span>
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
            FastAPI agent powered by the OpenAI Agents SDK and Gemini. Typed end to
            end, guarded by default, ready for your next idea.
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
              <strong>Verified in CI</strong>
              <p>Pytest, Ruff, Mypy, ESLint, TypeScript and a production Next.js build.</p>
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
            <code className="endpoint-chip">
              <span>POST</span> /chat
            </code>
          </div>

          <div className="chat-body" aria-live="polite">
            {messages.length === 0 && !isLoading ? (
              <div className="empty-state">
                <span className="empty-glyph" aria-hidden="true">
                  ✦
                </span>
                <h3>Start with a Python question.</h3>
                <p>
                  The assistant answers through your FastAPI backend. Conversations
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

        <aside className="side-panel" aria-label="Starter details">
          <div className="side-card">
            <p className="side-label">Under the hood</p>
            <ul className="spec-list">
              <li>
                <span>Frontend</span>
                <strong>Next.js 16 · App Router</strong>
              </li>
              <li>
                <span>Backend</span>
                <strong>FastAPI · Pydantic v2</strong>
              </li>
              <li>
                <span>Agent</span>
                <strong>OpenAI Agents SDK</strong>
              </li>
              <li>
                <span>Model</span>
                <strong>Gemini 2.5 Flash</strong>
              </li>
            </ul>
          </div>

          <div className="side-card side-card-accent">
            <p className="side-label">Guardrails online</p>
            <p className="side-note">
              Strict request schemas, per-client rate limiting, sanitized upstream
              errors, and optional API-key checks ship enabled.
            </p>
            <code className="side-code">{API_BASE_URL}/chat</code>
          </div>

          <div className="side-card side-card-quiet">
            <p className="side-label">Local tip</p>
            <p className="side-note">
              Start the backend on port <strong>8000</strong> and this app on port{" "}
              <strong>3000</strong>. Override the API URL with{" "}
              <code>NEXT_PUBLIC_API_URL</code>.
            </p>
          </div>
        </aside>
      </section>

      <footer className="footer">
        <span>Next.js + FastAPI AI Starter</span>
        <span>MIT · Built by Sohail Nawaz</span>
      </footer>
    </main>
  );
}
