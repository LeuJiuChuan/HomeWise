"""Web front end for the HDB Resale Price Advisor.

Serves web/index.html and a small JSON API on top of the same managers the CLI
uses (ai_manager, data_manager, logic_manager). Standard library only.

    python web_app.py            # http://127.0.0.1:8000
    PORT=9000 python web_app.py
"""

import json
import logging
import os
import threading
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Optional
from urllib.parse import parse_qs, urlparse

from ai_manager import AIManager, GeminiClient
from data_manager import (CsvTransactionLoader, JsonCacheStore, JsonResultStore,
                          RelaxationAnalyser, ResultStore, SearchCriteria,
                          StatsCalculator)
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
        stats = self.calculator.compute(self.recent.filter(search)).to_dict()
        relaxation = []
        if self.logic.needs_relaxation(stats["count"]):
            relaxation = RelaxationAnalyser(self.recent, self.calculator).report(
                search, self.logic.active_criteria(criteria))
        with self.lock:
            analysis, ai_error = self.ai.analyse_results(criteria, stats, relaxation)
            result = self.logic.assess_result(criteria, stats, relaxation, analysis)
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


class Handler(BaseHTTPRequestHandler):
    advisor: Advisor

    def log_message(self, fmt, *args):
        logging.getLogger("web_app").info("%s %s", self.address_string(), fmt % args)

    def _send_json(self, payload, status=HTTPStatus.OK):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self) -> dict:
        try:
            length = int(self.headers.get("Content-Length", 0))
            data = json.loads(self.rfile.read(length) or b"{}")
            return data if isinstance(data, dict) else {}
        except (ValueError, json.JSONDecodeError):
            return {}

    def do_GET(self):
        url = urlparse(self.path)
        if url.path == "/api/info":
            return self._send_json(self.advisor.info())
        if url.path == "/api/history":
            args = parse_qs(url.query)
            return self._send_json({"entries": self.advisor.history(
                args.get("town", [""])[0], args.get("flat_type", [""])[0])})
        if url.path in ("/", "/index.html"):
            try:
                with open(os.path.join(WEB_DIR, "index.html"), "rb") as f:
                    body = f.read()
            except OSError:
                return self._send_json({"error": "index.html not found"}, HTTPStatus.NOT_FOUND)
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        self._send_json({"error": "Not found"}, HTTPStatus.NOT_FOUND)

    def do_POST(self):
        path = urlparse(self.path).path
        data = self._read_json()
        if path == "/api/parse":
            result = self.advisor.parse(str(data.get("query", "")))
        elif path == "/api/search":
            criteria = data.get("criteria")
            if not isinstance(criteria, dict):
                return self._send_json({"error": "Missing criteria."}, HTTPStatus.BAD_REQUEST)
            result = self.advisor.search(" ".join(str(data.get("query", "")).split()), criteria)
        else:
            return self._send_json({"error": "Not found"}, HTTPStatus.NOT_FOUND)
        self._send_json(result, HTTPStatus.UNPROCESSABLE_ENTITY if "error" in result else HTTPStatus.OK)

    def do_DELETE(self):
        url = urlparse(self.path)
        if not url.path.startswith("/api/history/"):
            return self._send_json({"error": "Not found"}, HTTPStatus.NOT_FOUND)
        error = self.advisor.delete(url.path.rsplit("/", 1)[1])
        if error:
            return self._send_json({"error": error}, HTTPStatus.INTERNAL_SERVER_ERROR)
        self._send_json({"ok": True})


def main():
    config = AppConfig()
    config.setup_logging()
    advisor = Advisor(config)
    error = advisor.start()
    if error:
        raise SystemExit(error)
    Handler.advisor = advisor
    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", "8000"))
    server = ThreadingHTTPServer((host, port), Handler)
    shown = "localhost" if host in ("0.0.0.0", "") else host
    print(f"HDB Resale Price Advisor running at http://{shown}:{port}  (Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print()
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
