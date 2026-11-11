import logging
import os
from typing import Optional

from ai_manager import AIManager, GeminiClient
from data_manager import (CsvTransactionLoader, JsonCacheStore, JsonResultStore,
                          RelaxationAnalyser, ResultStore, SearchCriteria,
                          StatsCalculator, TransactionDataset)
from io_manager import ConsoleIO
from logic_manager import LogicManager


class AppConfig:
    """Where the files live. Environment variables override the defaults (as in Part 1)."""

    RECENT_MONTHS = 12

    def __init__(self, base_dir: Optional[str] = None):
        base_dir = base_dir or os.path.dirname(os.path.abspath(__file__))
        self.data_dir = os.environ.get("HDB_DATA_DIR", os.path.join(base_dir, "data"))
        self.data_path = os.environ.get("HDB_DATA_PATH", os.path.join(self.data_dir, "resale_flat_prices.csv"))
        self.results_path = os.path.join(self.data_dir, "results.json")
        self.cache_path = os.path.join(self.data_dir, "ai_cache.json")
        self.log_path = os.path.join(self.data_dir, "app.log")

    def setup_logging(self):
        """Keep log messages off the terminal, including when the log is unwritable."""
        try:
            os.makedirs(self.data_dir, exist_ok=True)
            logging.basicConfig(
                filename=self.log_path,
                level=logging.INFO,
                format="%(asctime)s %(name)s %(levelname)s %(message)s",
            )
        except OSError:
            logging.basicConfig(handlers=[logging.NullHandler()])


class App:
    """Association with the four managers: they are created outside and passed in,
    so tests can pass a FakeClient-backed AIManager or a store in a temp folder."""

    def __init__(self, config: AppConfig, io: ConsoleIO, ai: AIManager, logic: LogicManager,
                 store: ResultStore, loader: CsvTransactionLoader):
        self._config = config
        self._io = io
        self._ai = ai
        self._logic = logic
        self._store = store
        self._loader = loader
        self._calculator = StatsCalculator()
        self._recent: Optional[TransactionDataset] = None
        self._vocabulary: dict = {}
        self._window: tuple[str, str] = ("", "")

    @classmethod
    def create_default(cls) -> "App":
        """Wire up the real objects. The only place that names concrete classes."""
        config = AppConfig()
        return cls(
            config=config,
            io=ConsoleIO(),
            ai=AIManager(GeminiClient(), JsonCacheStore(config.cache_path)),
            logic=LogicManager(),
            store=JsonResultStore(config.results_path),
            loader=CsvTransactionLoader(config.data_path),
        )

    def _start(self) -> bool:
        """Load data, cache and saved searches. False if the data could not be loaded."""
        dataset, warning = self._loader.load()
        if dataset.is_empty():
            self._io.show_error(warning)
            return False
        if warning:
            self._io.show_warning(warning)
        self._recent = dataset.recent(self._config.RECENT_MONTHS)
        self._window = self._recent.month_range()
        self._vocabulary = dataset.vocabulary()
        for message in (self._ai.load_cache(), self._store.load()):
            if message:
                self._io.show_warning(message)
        return True

    def run(self):
        """Load search data, then handle new searches, saved searches and quitting."""
        self._config.setup_logging()
        if not self._start():
            return
        self._io.show_welcome(self._window, len(self._recent))
        while True:
            choice = self._io.get_menu_choice()
            if choice == "3":
                self._io.show_message("Goodbye.")
                return
            if choice == "2":
                wanted = self._io.prompt_past_filter()
                self._io.show_past_results(self._store.find(**wanted))
                continue
            status = "retry"
            while status == "retry":
                query = self._io.prompt_query()
                if query is None:
                    break
                status = self.run_search(query)

    def run_search(self, query: str) -> str:
        """Run one confirmed search; returns 'retry' or 'done'."""
        with self._io.ai_progress() as on_attempt:
            raw_criteria, error = self._ai.parse_query(query, self._vocabulary, on_attempt=on_attempt)
        if error:
            self._io.show_error(f"Could not understand the request right now ({error}). Please try again.")
            return "retry"

        criteria, notes, problem = self._logic.validate_criteria(raw_criteria, self._vocabulary)
        for note in notes:
            self._io.show_warning(note)
        if problem:
            self._io.show_error(problem + " Please mention at least a town, flat type, storey, size, lease or price.")
            return "retry"
        if not self._io.confirm_criteria(criteria):
            return "retry"

        search = SearchCriteria(criteria)
        matches = self._recent.filter(search)
        stats = self._calculator.compute(matches).to_dict()
        comparables = TransactionDataset.newest(matches, 5)
        relaxation = []
        if self._logic.needs_relaxation(stats["count"]):
            relaxation = RelaxationAnalyser(self._recent, self._calculator).report(
                search, self._logic.active_criteria(criteria))

        with self._io.ai_progress() as on_attempt:
            analysis, ai_error = self._ai.analyse_results(criteria, stats, relaxation, comparables=comparables, on_attempt=on_attempt)
        if ai_error:
            self._io.show_warning(f"AI analysis unavailable ({ai_error}). Showing the search figures only.")
        result = self._logic.assess_result(criteria, stats, relaxation, analysis)
        result["comparables"] = comparables
        
        with self._io.ai_progress() as on_attempt:
            on_attempt(1)
            result["listings"] = self._ai.find_listings(comparables, 3)

        entry = {
            "query_id": ResultStore.make_query_id(query),
            "query": query,
            "criteria": criteria,
            "result": result,
        }
        for message in (self._store.save(entry), self._ai.save_cache()):
            if message:
                self._io.show_warning(message)

        self._io.show_result(result, self._window)
        return "done"


if __name__ == "__main__":
    App.create_default().run()
