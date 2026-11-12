"""Abstract base for the application front ends (CLI and web).

The base class creates the managers and owns the search workflow and its state;
subclasses only decide how the app is hosted (``launch``).
"""

import threading
from abc import ABC, abstractmethod
from typing import Callable, Optional

from ai_manager import AIManager, GeminiClient
from config import AppConfig
from data_manager import (CsvTransactionLoader, RelaxationAnalyser, ResultStore,
                          SearchCriteria, StatsCalculator, StoreFactory, TransactionDataset)
from data_manager.users import JsonUserStore, UserStore
from io_manager import ConsoleIO, Formatter
from logic_manager import LogicManager
from logic_manager.auth import AuthService


class App(ABC):
    """Managers are created from the config by default, or passed in so tests can
    supply a FakeClient-backed AIManager or a store in a temp folder."""

    def __init__(self, config: Optional[AppConfig] = None, ai: Optional[AIManager] = None,
                 logic: Optional[LogicManager] = None, store: Optional[ResultStore] = None,
                 loader: Optional[CsvTransactionLoader] = None,
                 users: Optional[UserStore] = None):
        self._config = config or AppConfig()
        default_store, default_cache = None, None
        if ai is None or store is None:
            default_store, default_cache = StoreFactory.create(
                self._config.results_path, self._config.cache_path)
        self.ai = ai or AIManager(GeminiClient(), default_cache)
        self.logic = logic or LogicManager()
        self.store = store or default_store
        self.loader = loader or CsvTransactionLoader(self._config.data_path)
        self.calculator = StatsCalculator()
        self.users = users or JsonUserStore(self._config.users_path)  # accounts in users.json
        self.auth = AuthService(self.users)
        self.current_user: Optional[str] = None  # set after log in; None = not signed in
        self._lock = threading.Lock()
        self._recent = None
        self._vocabulary: dict = {}
        self._window = ("", "")
        self.warnings: list[str] = []

    @abstractmethod
    def launch(self) -> None:
        """Start the app and block until it exits."""

    def start(self) -> Optional[str]:
        dataset, warning = self.loader.load()
        if dataset.is_empty():
            return warning or "No transaction data could be loaded."
        if warning:
            self.warnings.append(warning)
        self._recent = dataset.recent(self._config.RECENT_MONTHS)
        self._window = self._recent.month_range()
        self._vocabulary = dataset.vocabulary()
        for message in (self.ai.load_cache(), self.store.load(), self.users.load()):
            if message:
                self.warnings.append(message)
        return None

    def storage_label(self) -> str:
        """Where saved searches are kept, e.g. 'Supabase database' or 'JSON files'."""
        store = type(self.store).__name__
        if store == "PostgresResultStore":
            return "Supabase database"
        return "JSON files (database not in use)"

    def info(self) -> dict:
        return {
            "window": list(self._window),
            "record_count": len(self._recent),
            "towns": self._vocabulary["towns"],
            "flat_types": self._vocabulary["flat_types"],
            "min_query_length": ConsoleIO.MIN_QUERY_LENGTH,
            "disclaimer": ConsoleIO.DISCLAIMER,
            "warnings": self.warnings,
            "storage": self.storage_label(),
        }

    def parse(self, query: str, on_attempt: Optional[Callable[[int], None]] = None) -> dict:
        query = " ".join(query.split())
        if len(query) < ConsoleIO.MIN_QUERY_LENGTH:
            return {"error": f"Please give more detail ({len(query)}/{ConsoleIO.MIN_QUERY_LENGTH} characters)."}
        with self._lock:
            raw, error = self.ai.parse_query(query, self._vocabulary, on_attempt=on_attempt)
            self.ai.save_cache()
        if error:
            return {"error": f"Could not understand the request right now ({error}). Please try again."}
        criteria, notes, problem = self.logic.validate_criteria(raw, self._vocabulary)
        if problem:
            return {"error": problem + " Please mention at least a town, flat type, storey, size, lease or price.",
                    "notes": notes}
        return {"query": query, "criteria": criteria, "lines": Formatter.criteria_lines(criteria),
                "notes": notes}

    def search(self, query: str, criteria: dict,
               on_attempt: Optional[Callable[[int], None]] = None,
               username: Optional[str] = None) -> dict:
        """Run a search. Signed-in users' searches are saved; guests' are shown but never saved."""
        criteria, _, problem = self.logic.validate_criteria(criteria, self._vocabulary)
        if problem:
            return {"error": problem}
        search = SearchCriteria(criteria)
        matches = self._recent.filter(search)
        stats = self.calculator.compute(matches).to_dict()
        comparables = TransactionDataset.newest(matches, 5)
        relaxation = []
        if self.logic.needs_relaxation(stats["count"]):
            relaxation = RelaxationAnalyser(self._recent, self.calculator).report(
                search, self.logic.active_criteria(criteria))
        listings = self.ai.find_listings(comparables, 3)
        with self._lock:
            analysis, ai_error = self.ai.analyse_results(
                criteria, stats, relaxation, comparables=comparables, on_attempt=on_attempt)
            result = self.logic.assess_result(criteria, stats, relaxation, analysis)
            result["comparables"] = comparables
            result["listings"] = listings
            owner = username or self.current_user  # None = guest
            # the username is part of the id, so the same query by two users gives two entries
            entry = {"query_id": ResultStore.make_query_id(f"{owner or 'guest'} {query}"), "query": query,
                     "criteria": criteria, "result": result}
            saves = (self.store.save(entry), self.ai.save_cache()) if owner else (self.ai.save_cache(),)
            warnings = [message for message in saves if message]
            if owner:
                linked = self.users.add_search(owner, entry["query_id"])
                if linked:
                    warnings.append(linked)
        if ai_error:
            warnings.insert(0, f"AI analysis unavailable ({ai_error}). Showing the search figures only.")
        return {"entry": self.present(entry), "warnings": warnings}

    def history(self, town: str, flat_type: str, username: Optional[str] = None) -> list[dict]:
        """The signed-in user's own saved searches. Guests have none."""
        owner = username or self.current_user
        if not owner:
            return []
        with self._lock:
            mine = self.users.search_ids(owner)
            entries = [entry for entry in self.store.find(town=town.strip(), flat_type=flat_type.strip())
                       if entry.get("query_id") in mine]
        return [self.present(entry) for entry in reversed(entries)]

    def delete(self, query_id: str, username: Optional[str] = None) -> Optional[str]:
        """Delete one of the signed-in user's saved searches (never someone else's)."""
        owner = username or self.current_user
        with self._lock:
            if not owner or query_id not in self.users.search_ids(owner):
                return f"No saved search with id {query_id}."
            error = self.store.delete(query_id)
            return error or self.users.remove_search(owner, query_id)

    def register(self, username: str, password: str) -> tuple[Optional[str], Optional[str]]:
        """Create an account. Returns (username, None) or (None, error)."""
        with self._lock:
            user, error = self.auth.register(username.strip().lower(), password)
        return (None, error) if error else (user.username, None)

    def change_password(self, username: str, current: str, new: str) -> Optional[str]:
        """Returns an error or None."""
        with self._lock:
            return self.auth.change_password(username, current, new)

    def delete_account(self, username: str, password: str) -> Optional[str]:
        """Delete the account and all of its saved searches. Returns an error or None."""
        with self._lock:
            query_ids = self.users.search_ids(username)
            error = self.auth.delete_account(username, password)
            if error:
                return error
            for query_id in query_ids:
                self.store.delete(query_id)
            if self.current_user == username:
                self.current_user = None
        return None

    def login(self, username: str, password: str) -> tuple[Optional[str], Optional[str]]:
        """Check a log in. Returns (username, None) or (None, error)."""
        with self._lock:
            user, error = self.auth.login(username.strip().lower(), password)
        return (None, error) if error else (user.username, None)

    @staticmethod
    def present(entry: dict) -> dict:
        criteria = entry.get("criteria", {})
        return {**entry, "lines": Formatter.criteria_lines(criteria),
                "summary": Formatter.criteria_summary(criteria) or entry.get("query", "")[:90]}