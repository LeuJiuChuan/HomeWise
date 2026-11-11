"""Web front end for local runs, Docker and Vercel.

``python main.py web`` serves http://127.0.0.1:8000. HOST and PORT override the
listening address; Vercel imports the WSGI ``app`` through ``index.py``.
"""

import os
import tempfile
import threading
from typing import Callable, Optional

from flask import Flask, jsonify, request, send_from_directory

from app import App
from config import AppConfig
from io_manager import ConsoleIO

MIN_QUERY_LENGTH = ConsoleIO.MIN_QUERY_LENGTH
WEB_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "web")


def create_app(*, initialize=False, app_factory: Optional[Callable[[AppConfig], App]] = None):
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
                instance = (app_factory or WebApp)(config)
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


class WebApp(App):
    """Hosts the Flask app with the same defaults used by the Docker image.
    Each Flask app keeps one instance as its shared workflow and state."""

    def launch(self) -> None:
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
