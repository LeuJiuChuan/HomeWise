"""FakeClient: scripted replies for tests (no network, no API key)."""
import json
from typing import Optional

from .ai_client import AIClient


class FakeClient(AIClient):
    """Returns pre-written replies in order, for tests that must not call the real API.

    Each reply is response text, a dict (sent as JSON), or ("error", "message") to
    simulate an API failure. It remembers every prompt it was sent.
    """

    def __init__(self, replies: list):
        self._replies = list(replies)
        self._prompts: list[str] = []

    @property
    def model_name(self) -> str:
        return "fake-model"

    @property
    def prompts(self) -> list[str]:
        return list(self._prompts)

    def generate(self, prompt: str) -> tuple[Optional[str], Optional[str]]:
        self._prompts.append(prompt)
        if not self._replies:
            return None, "FakeClient has no replies left."
        reply = self._replies.pop(0)
        if isinstance(reply, tuple) and reply[0] == "error":
            return None, reply[1]
        if isinstance(reply, dict):
            reply = json.dumps(reply)
        return reply, None
