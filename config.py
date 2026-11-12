import logging
import os
from typing import Optional


class AppConfig:
    """Where the files live. Environment variables override the defaults (as in Part 1)."""

    RECENT_MONTHS = 12

    def __init__(self, base_dir: Optional[str] = None):
        base_dir = base_dir or os.path.dirname(os.path.abspath(__file__))
        self.data_dir = os.environ.get("HDB_DATA_DIR", os.path.join(base_dir, "data"))
        self.data_path = os.environ.get("HDB_DATA_PATH", os.path.join(self.data_dir, "resale_flat_prices.csv"))
        self.results_path = os.path.join(self.data_dir, "results.json")
        self.cache_path = os.path.join(self.data_dir, "ai_cache.json")
        self.users_path = os.path.join(self.data_dir, "users.json")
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
