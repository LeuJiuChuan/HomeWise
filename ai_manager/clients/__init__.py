"""Clients: anything that can answer a prompt."""
from .ai_client import AIClient
from .gemini_client import GeminiClient
from .fake_client import FakeClient

__all__ = ["AIClient", "GeminiClient", "FakeClient"]
