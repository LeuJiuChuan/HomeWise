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
               on_attempt: Optional[Callable[[int], None]] = None) -> dict:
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
            owner = f"{self.current_user} " if self.current_user else ""  # same query, different users: separate entries
            entry = {"query_id": ResultStore.make_query_id(owner + query), "query": query,
                     "criteria": criteria, "result": result}
            warnings = [message for message in
                        (self.store.save(entry), self.ai.save_cache()) if message]
            if self.current_user:
                linked = self.users.add_search(self.current_user, entry["query_id"])
                if linked:
                    warnings.append(linked)
        if ai_error:
            warnings.insert(0, f"AI analysis unavailable ({ai_error}). Showing the search figures only.")
        return {"entry": self.present(entry), "warnings": warnings}

    def history(self, town: str, flat_type: str) -> list[dict]:
        with self._lock:
            entries = self.store.find(town=town.strip(), flat_type=flat_type.strip())
            if self.current_user:  # signed in: only this user's own saved searches
                mine = self.users.search_ids(self.current_user)
                entries = [entry for entry in entries if entry.get("query_id") in mine]
        return [self.present(entry) for entry in reversed(entries)]

    def delete(self, query_id: str) -> Optional[str]:
        with self._lock:
            return self.store.delete(query_id)

    @staticmethod
    def present(entry: dict) -> dict:
        criteria = entry.get("criteria", {})
        return {**entry, "lines": Formatter.criteria_lines(criteria),
                "summary": Formatter.criteria_summary(criteria) or entry.get("query", "")[:90]}