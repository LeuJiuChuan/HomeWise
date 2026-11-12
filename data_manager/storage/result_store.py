import hashlib
from abc import ABC, abstractmethod
from typing import Optional


class ResultStore(ABC):
    """Interface for saved searches. The app only talks to this type
    (PostgresResultStore keeps them in Supabase)."""

    @staticmethod
    def make_query_id(query: str) -> str:
        """Stable short id for a query (case and spacing ignored)."""
        normalised = " ".join(query.lower().split())
        return hashlib.sha1(normalised.encode("utf-8")).hexdigest()[:12]

    @abstractmethod
    def load(self) -> str:
        """Read saved searches into the store. Returns a warning ('' if fine)."""

    @abstractmethod
    def save(self, entry: dict) -> Optional[str]:
        """Add the entry, or replace the one with the same query_id. Returns an error or None."""

    @abstractmethod
    def get_all(self) -> list[dict]:
        """Every saved search, oldest first. Raises StorageError if they cannot be read."""

    @abstractmethod
    def update_note(self, query_id: str, note: str) -> Optional[str]:
        """Attach the buyer's note to a saved search. Returns an error or None."""

    @abstractmethod
    def delete(self, query_id: str) -> Optional[str]:
        """Remove a saved search. Returns an error or None."""

    def find(self, town: str = "", flat_type: str = "", label: str = "") -> list[dict]:
        """Filter saved searches by town, flat type and/or outcome label (blank = any).

        Written once here and inherited by every store, because it only needs get_all().
        """
        found = []
        for entry in self.get_all():
            criteria = entry.get("criteria", {})
            if town and town.upper() not in criteria.get("towns", []):
                continue
            if flat_type and flat_type.upper() not in criteria.get("flat_types", []):
                continue
            if label and label.lower() not in entry.get("result", {}).get("label", "").lower():
                continue
            found.append(entry)
        return found
