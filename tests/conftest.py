"""Test bootstrap: provide safe placeholder configuration before importing main."""

import os
import secrets

os.environ.setdefault("GROQ_API_KEY", secrets.token_urlsafe(24))
os.environ.setdefault("BASE_URL", "https://api.groq.com/openai/v1")
os.environ.setdefault("MODEL_NAME", "llama-3.3-70b-versatile")
