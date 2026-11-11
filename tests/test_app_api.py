"""Flask API tests using a temporary dataset and a scripted AI client."""

import csv
import os
import tempfile
import unittest

from ai_manager import AIManager, FakeClient
from web_app import WebApp, create_app
from data_manager import CsvTransactionLoader, JsonCacheStore, JsonResultStore
from logic_manager import LogicManager


ROW = {
    "month": "2025-01", "town": "bedok", "flat_type": "4 room", "block": "1",
    "street_name": "ST", "storey_range": "07 TO 09", "floor_area_sqm": "90",
    "flat_model": "A", "lease_commence_date": "1990",
    "remaining_lease": "60 years 02 months", "resale_price": "450000",
}
PARSE_REPLY = {
    "towns": ["BEDOK"], "flat_types": ["4 ROOM"], "min_storey": None,
    "max_storey": None, "min_area": None, "max_area": None,
    "min_lease_years": None, "min_price": None, "max_price": None,
    "firm": ["town"], "unresolved": [],
}
ANALYSIS_REPLY = {
    "binding_constraint": {"criterion": "none", "explanation": "There is one matching sale."},
    "profile_summary": "One recent sale.",
    "pros": [{"point": "A match exists", "figure": "1 sale"}],
    "cons": [],
    "confidence": 0.8,
    "reasoning": "The result is based on one completed sale.",
}


class FlaskApiTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.mkdtemp()
        self.data_path = os.path.join(self.folder, "flats.csv")
        with open(self.data_path, "w", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(file, fieldnames=ROW)
            writer.writeheader()
            writer.writerow(ROW)
        replies = [PARSE_REPLY, ANALYSIS_REPLY]
        self.ai = AIManager(
            FakeClient(replies), JsonCacheStore(os.path.join(self.folder, "cache.json")),
            sleep=lambda _: None,
        )

        def make_app(config):
            return WebApp(
                config, self.ai, LogicManager(),
                JsonResultStore(os.path.join(self.folder, "results.json")),
                CsvTransactionLoader(self.data_path),
            )

        self.app = create_app(app_factory=make_app)
        self.app.config.update(TESTING=True)
        self.client = self.app.test_client()

    def test_info_returns_dataset_metadata(self):
        response = self.client.get("/api/info")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["record_count"], 1)
        self.assertIn("BEDOK", response.json["towns"])
        self.assertEqual(response.headers["Cache-Control"], "no-store")

    def test_parse_and_search_workflow(self):
        query = "I want a four room flat in Bedok with a reasonable completed sale price."
        parsed = self.client.post("/api/parse", json={"query": query})

        self.assertEqual(parsed.status_code, 200)
        self.assertEqual(parsed.json["criteria"]["towns"], ["BEDOK"])

        searched = self.client.post("/api/search", json={
            "query": query, "criteria": parsed.json["criteria"],
        })
        self.assertEqual(searched.status_code, 200)
        self.assertEqual(searched.json["entry"]["result"]["match_count"], 1)

        history = self.client.get("/api/history?town=bedok")
        self.assertEqual(history.status_code, 200)
        self.assertEqual(len(history.json["entries"]), 1)

        query_id = history.json["entries"][0]["query_id"]
        deleted = self.client.delete(f"/api/history/{query_id}")
        self.assertEqual(deleted.status_code, 200)
        self.assertEqual(self.client.get("/api/history").json["entries"], [])

    def test_invalid_requests_return_client_errors(self):
        short = self.client.post("/api/parse", json={"query": "too short"})
        missing = self.client.post("/api/search", json={"query": "anything"})
        not_found = self.client.get("/api/does-not-exist")

        self.assertEqual(short.status_code, 422)
        self.assertIn("error", short.json)
        self.assertEqual(missing.status_code, 400)
        self.assertEqual(not_found.status_code, 404)


if __name__ == "__main__":
    unittest.main()
