"""AIManager: what main.py calls; owns the steps, the cache and the listing finder."""
import time
from typing import TYPE_CHECKING, Callable, Optional

from ..clients.ai_client import AIClient
from ..search.listing_finder import ListingFinder
from ..steps.analysis_step import AnalysisStep
from ..steps.parse_step import ParseStep

if TYPE_CHECKING:                       # only read by the editor / type checker, never at run time
    from data_manager import PostgresCacheStore


class AIManager:
    """What main.py talks to. Owns the cache dict, both steps and the listing finder
    (composition); uses an AIClient and a cache store passed in from outside (association)."""

    def __init__(self, client: AIClient, cache_store: "PostgresCacheStore",
                 sleep: Callable[[float], None] = time.sleep):
        self._cache_store = cache_store
        self._cache: dict = {}
        self._parse = ParseStep(client, self._cache, sleep)
        self._analysis = AnalysisStep(client, self._cache, sleep)
        self._listings = ListingFinder(client)
        self._client = client

    def load_cache(self) -> str:
        """Read the saved cache from the database. Returns a warning ('' if fine)."""
        data, warning = self._cache_store.load()
        self._cache.clear()           # keep the same dict object the steps already hold
        self._cache.update(data)
        return warning

    def save_cache(self) -> Optional[str]:
        """Save the cache to the database. Returns an error message or None."""
        return self._cache_store.save(self._cache)

    def parse_query(self, query: str, vocabulary: dict,
                    on_attempt: Optional[Callable[[int], None]] = None
                    ) -> tuple[Optional[dict], Optional[str]]:
        return self._parse.run(query, vocabulary, on_attempt=on_attempt)

    def analyse_results(self, criteria: dict, stats: dict, relaxation: list[dict],
                        comparables: Optional[list[dict]] = None,
                        on_attempt: Optional[Callable[[int], None]] = None
                        ) -> tuple[Optional[dict], Optional[str]]:
        return self._analysis.run(criteria, stats, relaxation, comparables, on_attempt=on_attempt)

    # The listing code lives in search/listing_finder.py; these keep the old names working.
    fallback_listing_url = staticmethod(ListingFinder.fallback_listing_url)

    def find_listings(self, comparables: list[dict], count: int = 3) -> list[Optional[str]]:
        """Return up to `count` listing URLs (or None) similar to the newest comparable sales."""
        return self._listings.find_listings(comparables, count)
