"""Web interface for local runs, Docker and Vercel.

Run ``python app.py`` and open http://127.0.0.1:8000.
HOST and PORT override the listening address; Vercel imports the WSGI ``app``.
"""

import os
import tempfile
import threading
from typing import Optional

from flask import Flask, jsonify, request, send_from_directory

from ai_manager import AIManager, GeminiClient
from data_manager import (CsvTransactionLoader, JsonCacheStore, JsonResultStore,
                          RelaxationAnalyser, ResultStore, SearchCriteria,
                          StatsCalculator, TransactionDataset)
from io_manager import ConsoleIO, Formatter
from logic_manager import LogicManager
from main import AppConfig

MIN_QUERY_LENGTH = ConsoleIO.MIN_QUERY_LENGTH
WEB_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "web")


class Advisor:
    """The CLI's App.run_search pipeline, split into parse / search steps for the browser."""

    def __init__(self, config: AppConfig):
        self.config = config
        self.logic = LogicManager()
        self.calculator = StatsCalculator()
        self.store = JsonResultStore(config.results_path)
        self.ai = AIManager(GeminiClient(), JsonCacheStore(config.cache_path))
        self.loader = CsvTransactionLoader(config.data_path)
        self.lock = threading.Lock()          # the stores and cache are plain dicts/files
        self.warnings: list[str] = []
        self.recent = None
        self.vocabulary: dict = {}
        self.window = ("", "")

    def start(self) -> Optional[str]:
        """Load data, cache and saved searches. Returns an error message or None."""
        dataset, warning = self.loader.load()
        if dataset.is_empty():
            return warning or "No transaction data could be loaded."
        if warning:
            self.warnings.append(warning)
        self.recent = dataset.recent(self.config.RECENT_MONTHS)
        self.window = self.recent.month_range()
        self.vocabulary = dataset.vocabulary()
        for message in (self.ai.load_cache(), self.store.load()):
            if message:
                self.warnings.append(message)
        return None

    def info(self) -> dict:
        return {
            "window": list(self.window),
            "record_count": len(self.recent),
            "towns": self.vocabulary["towns"],
            "flat_types": self.vocabulary["flat_types"],
            "min_query_length": MIN_QUERY_LENGTH,
            "disclaimer": ConsoleIO.DISCLAIMER,
            "warnings": self.warnings,
        }

    def parse(self, query: str) -> dict:
        """Steps 1-2: prose -> validated criteria for the buyer to confirm."""
        query = " ".join(query.split())
        if len(query) < MIN_QUERY_LENGTH:
            return {"error": f"Please give more detail ({len(query)}/{MIN_QUERY_LENGTH} characters)."}
        with self.lock:
            raw, error = self.ai.parse_query(query, self.vocabulary)
            self.ai.save_cache()
        if error:
            return {"error": f"Could not understand the request right now ({error}). Please try again."}
        criteria, notes, problem = self.logic.validate_criteria(raw, self.vocabulary)
        if problem:
            return {"error": problem + " Please mention at least a town, flat type, storey, size, lease or price.",
                    "notes": notes}
        return {"query": query, "criteria": criteria, "lines": Formatter.criteria_lines(criteria),
                "notes": notes}

    def search(self, query: str, criteria: dict) -> dict:
        """Steps 3-6: statistics, relaxation, AI analysis, assessment, save."""
        criteria, _, problem = self.logic.validate_criteria(criteria, self.vocabulary)
        if problem:
            return {"error": problem}
        search = SearchCriteria(criteria)
        matches = self.recent.filter(search)
        stats = self.calculator.compute(matches).to_dict()
        comparables = TransactionDataset.newest(matches, 5)
        relaxation = []
        if self.logic.needs_relaxation(stats["count"]):
            relaxation = RelaxationAnalyser(self.recent, self.calculator).report(
                search, self.logic.active_criteria(criteria))
        listings = self.ai.find_listings(comparables, 3)
        with self.lock:
            analysis, ai_error = self.ai.analyse_results(criteria, stats, relaxation,
                                                         comparables=comparables)
            result = self.logic.assess_result(criteria, stats, relaxation, analysis)
            result["comparables"] = comparables
            result["listings"] = listings
            entry = {"query_id": ResultStore.make_query_id(query), "query": query,
                     "criteria": criteria, "result": result}
            warnings = [m for m in (self.store.save(entry), self.ai.save_cache()) if m]
        if ai_error:
            warnings.insert(0, f"AI analysis unavailable ({ai_error}). Showing the search figures only.")
        return {"entry": self.present(entry), "warnings": warnings}
    
    def history(self, town: str, flat_type: str) -> list[dict]:
        with self.lock:
            entries = self.store.find(town=town.strip(), flat_type=flat_type.strip())
        return [self.present(entry) for entry in reversed(entries)]     # newest first

    def delete(self, query_id: str) -> Optional[str]:
        with self.lock:
            return self.store.delete(query_id)

    @staticmethod
    def present(entry: dict) -> dict:
        """Add display text the browser should not have to rebuild."""
        criteria = entry.get("criteria", {})
        return {**entry, "lines": Formatter.criteria_lines(criteria),
                "summary": Formatter.criteria_summary(criteria) or entry.get("query", "")[:90]}


def create_app(*, initialize=False):
    app = Flask(__name__, static_folder=None)
    app.config["MAX_CONTENT_LENGTH"] = 64 * 1024
    startup_lock = threading.Lock()

    def advisor():
        # Initialize once per function instance, including concurrent cold requests.
        with startup_lock:
            if "advisor" not in app.extensions:
                config = AppConfig()
                hosted = bool(os.environ.get("VERCEL"))
                if hosted:
                    # The deployed source is read-only; keep the CSV bundled and
                    # writes in temporary storage, without loading local history.
                    config.data_dir = tempfile.mkdtemp(prefix="homewise-")
                    config.data_path = os.environ.get(
                        "HDB_DATA_PATH",
                        os.path.join(os.path.dirname(__file__), "data", "resale_flat_prices.csv"),
                    )
                    config.results_path = os.path.join(config.data_dir, "results.json")
                    config.cache_path = os.path.join(config.data_dir, "ai_cache.json")
                    config.log_path = os.path.join(config.data_dir, "app.log")
                config.setup_logging()
                instance = Advisor(config)
                error = instance.start()
                if error:
                    raise RuntimeError(error)
                if hosted:
                    instance.warnings.append(
                        "Demo hosting: search history and AI cache are temporary, "
                        "shared by visitors on this instance, and may reset at any time."
                    )
                app.extensions["advisor"] = instance
            return app.extensions["advisor"]

    @app.after_request
    def disable_api_cache(response):
        if request.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.get("/")
    @app.get("/index.html")
    def index():
        return send_from_directory(WEB_DIR, "index.html")

    @app.get("/api/info")
    def info():
        return jsonify(advisor().info())

    @app.get("/api/history")
    def history():
        return jsonify(entries=advisor().history(
            request.args.get("town", ""), request.args.get("flat_type", "")))

    @app.post("/api/parse")
    @app.post("/api/search")
    def search():
        data = request.get_json(silent=True)
        data = data if isinstance(data, dict) else {}
        query = " ".join(str(data.get("query", "")).split())
        if request.path == "/api/parse":
            # Reject invalid input before loading the dataset or calling Gemini.
            if len(query) < MIN_QUERY_LENGTH:
                return jsonify(error=f"Please give more detail ({len(query)}/{MIN_QUERY_LENGTH} characters)."), 422
            result = advisor().parse(query)
        else:
            criteria = data.get("criteria")
            if not isinstance(criteria, dict):
                return jsonify(error="Missing criteria."), 400
            result = advisor().search(query, criteria)
        return jsonify(result), 422 if "error" in result else 200

    @app.delete("/api/history/<query_id>")
    def delete(query_id):
        error = advisor().delete(query_id)
        if error:
            return jsonify(error=error), 500
        return jsonify(ok=True)

    @app.errorhandler(404)
    def not_found(error):
        return jsonify(error="Not found"), 404

    if initialize:
        advisor()
    return app


def main():
    """Start the web interface with the same defaults used by the Docker image."""
    try:
        local_app = create_app(initialize=True)
    except RuntimeError as error:
        raise SystemExit(str(error)) from error
    local_app.run(
        host=os.environ.get("HOST", "127.0.0.1"),
        port=int(os.environ.get("PORT", "8000")),
        threaded=True,
        debug=False,
        use_reloader=False,
    )


app = create_app()


if __name__ == "__main__":
    main()
 