"""AIClient: the interface every client follows."""
from abc import ABC, abstractmethod
from typing import Optional


class AIClient(ABC):
    """Anything that can answer a prompt. AIStep only depends on this interface."""

    @property
    @abstractmethod
    def model_name(self) -> str:
        """Name used in the cache key, so a different model never reuses old answers."""

    @abstractmethod
    def generate(self, prompt: str) -> tuple[Optional[str], Optional[str]]:
        """Send one prompt. Returns (text, error); never raises."""

    def search_listing(self, prompt: str) -> tuple[Optional[str], Optional[str]]:
        """Find one real web page for the prompt. Returns (url, error). Default: not supported."""
        return None, "listing search is not supported by this client"
