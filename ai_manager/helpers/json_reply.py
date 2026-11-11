"""JsonReply: pulls a JSON object out of model text."""
import json
import re
from typing import Optional


class JsonReply:
    """Static helpers for reading model replies."""

    @staticmethod
    def is_number(value) -> bool:
        """True for ints and floats (booleans are not numbers here)."""
        return isinstance(value, (int, float)) and not isinstance(value, bool)

    @staticmethod
    def extract(text: str) -> Optional[dict]:
        """Parse JSON from model text, tolerating markdown fences. Returns None if not parseable."""
        cleaned = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.MULTILINE).strip()
        for candidate in (cleaned, cleaned[cleaned.find("{"):cleaned.rfind("}") + 1]):
            try:
                data = json.loads(candidate)
            except (json.JSONDecodeError, ValueError):
                continue
            if isinstance(data, dict):
                return data
        return None
