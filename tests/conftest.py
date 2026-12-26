"""Test bootstrap: provide safe placeholder configuration before importing main."""

import os

os.environ.setdefault("GROQ_API_KEY", "test-placeholder-groq-key")
os.environ.setdefault("BASE_URL", "https://api.groq.com/openai/v1")
os.environ.setdefault("MODEL_NAME", "llama-3.3-70b-versatile")
