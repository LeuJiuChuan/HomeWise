from typing import Optional


class SearchResult:
    """Summary statistics for one set of matching transactions."""

    def __init__(self, count: int, details: Optional[dict] = None):
        self._count = count
        self._details = details or {}

    @property
    def count(self) -> int:
        return self._count

    def get(self, key: str, default=None):
        """Read one figure, e.g. result.get('median_lease_years')."""
        return self._details.get(key, default)

    def to_dict(self) -> dict:
        """Same dict shape as Part 1's compute_stats (empty input gives {'count': 0})."""
        return {"count": self._count, **self._details}
