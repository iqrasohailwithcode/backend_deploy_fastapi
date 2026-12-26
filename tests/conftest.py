"""Test bootstrap: provide safe placeholder configuration before importing main."""

import os
import secrets

os.environ.setdefault("GEMINI_API_KEY", secrets.token_urlsafe(24))
os.environ.setdefault("BASE_URL", "https://example.invalid/v1")
os.environ.setdefault("MODEL_NAME", "test-model")
