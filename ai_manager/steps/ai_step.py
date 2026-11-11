"""AIStep: shared cache + retry + validate loop (template method)."""
import hashlib
import time
from abc import ABC, abstractmethod
from typing import Callable, Optional

from ..clients.ai_client import AIClient
from ..constants import logger
from ..helpers.json_reply import JsonReply


class AIStep(ABC):
    """One AI task. run() is the same for every step (template method); subclasses
    only say how to build their prompt and how to check the reply."""

    MAX_ATTEMPTS = 3            # first try plus two retries, at most 3 calls per step

    def __init__(self, client: AIClient, cache: dict, sleep: Callable[[float], None] = time.sleep):
        self._client = client       # association: the client is shared with other steps
        self._cache = cache         # the AIManager's cache dict, shared by reference
        self._sleep = sleep         # tests pass a no-op so retries are instant

    @property
    @abstractmethod
    def name(self) -> str:
        """Short name for log messages, e.g. 'parse'."""

    @abstractmethod
    def build_prompt(self, *inputs) -> str:
        """Turn this step's inputs into the prompt text."""

    @abstractmethod
    def validate(self, data) -> tuple[bool, str]:
        """Check the reply has the expected keys and types. Returns (ok, problem)."""

    def run(self, *inputs, on_attempt: Optional[Callable[[int], None]] = None
            ) -> tuple[Optional[dict], Optional[str]]:
        """Build the prompt, then use the cache or the client with up to 3 attempts."""
        try:
            prompt = self.build_prompt(*inputs)
        except (KeyError, TypeError, ValueError) as error:
            logger.warning("Could not build the %s prompt: %s", self.name, error)
            return None, f"Could not build the prompt ({type(error).__name__}: {error})"
        return self._generate_validated(prompt, on_attempt)

    def _cache_key(self, prompt: str) -> str:
        return hashlib.sha256(f"{self._client.model_name}|{prompt}".encode("utf-8")).hexdigest()

    def _generate_validated(self, prompt: str, on_attempt: Optional[Callable[[int], None]]
                            ) -> tuple[Optional[dict], Optional[str]]:
        """Validate and cache replies, reporting attempts before retry waits."""
        key = self._cache_key(prompt)
        if key in self._cache and self.validate(self._cache[key])[0]:
            return self._cache[key], None
        last_error = "unknown error"
        if on_attempt:
            on_attempt(1)
        for attempt in range(1, self.MAX_ATTEMPTS + 1):
            text, error = self._client.generate(prompt)
            if error:
                last_error = error
            else:
                data = JsonReply.extract(text)
                if data is None:
                    last_error = "response was not valid JSON"
                else:
                    valid, problem = self.validate(data)
                    if valid:
                        self._cache[key] = data
                        return data, None
                    last_error = f"response failed schema check: {problem}"
            logger.warning("AI attempt %d/%d failed: %s", attempt, self.MAX_ATTEMPTS, last_error)
            if attempt < self.MAX_ATTEMPTS:
                if on_attempt:
                    on_attempt(attempt + 1)
                if error:
                    self._sleep(3 * attempt)
        return None, last_error
