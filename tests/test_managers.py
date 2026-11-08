"""Offline tests: no Gemini API key and no network needed. Run with: python -m unittest"""

import os
import tempfile
import unittest

from ai_manager import AIManager, FakeClient
from data_manager import JsonCacheStore, JsonResultStore, SearchCriteria, Transaction
from logic_manager import AssessmentContext, BudgetUnrealisticRule, LogicManager

PARSE_REPLY = {"towns": ["BEDOK"], "flat_types": ["4 ROOM"], "min_storey": None, "max_storey": None,
               "min_area": None, "max_area": None, "min_lease_years": None, "min_price": None,
               "max_price": None, "firm": [], "unresolved": []}
VOCAB = {"towns": ["BEDOK"], "flat_types": ["4 ROOM"], "storey_bands": []}


def make_ai(replies, folder):
    return AIManager(FakeClient(replies), JsonCacheStore(os.path.join(folder, "cache.json")),
                     sleep=lambda seconds: None)


class AIManagerTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.mkdtemp()

    def test_parse_succeeds_after_bad_reply(self):
        ai = make_ai(["not json", PARSE_REPLY], self.folder)
        data, error = ai.parse_query("4 room in Bedok", VOCAB)
        self.assertIsNone(error)
        self.assertEqual(data["towns"], ["BEDOK"])

    def test_gives_up_after_three_attempts(self):
        ai = make_ai([("error", "down")] * 3, self.folder)
        data, error = ai.parse_query("4 room in Bedok", VOCAB)
        self.assertIsNone(data)
        self.assertEqual(error, "down")

    def test_cache_is_reused(self):
        ai = make_ai([PARSE_REPLY], self.folder)
        ai.parse_query("4 room in Bedok", VOCAB)
        data, error = ai.parse_query("4 room in Bedok", VOCAB)   # FakeClient has no replies left
        self.assertIsNone(error)


class LogicTests(unittest.TestCase):
    def test_budget_rule_needs_all_three_conditions(self):
        rule = BudgetUnrealisticRule()
        self.assertTrue(rule.applies(AssessmentContext(2, "price", 0.8, False, 70)))
        self.assertFalse(rule.applies(AssessmentContext(2, "town", 0.8, False, 70)))
        self.assertFalse(rule.applies(AssessmentContext(2, "price", 0.5, False, 70)))

    def test_no_matches_label(self):
        logic = LogicManager()
        self.assertEqual(logic.decide_label(AssessmentContext(0, None, 0.0, True, None)), "No matches")


class DataTests(unittest.TestCase):
    ROW = {"month": "2025-01", "town": "bedok", "flat_type": "4 room", "block": "1", "street_name": "ST",
           "storey_range": "07 TO 09", "floor_area_sqm": "90", "flat_model": "A",
           "lease_commence_date": "1990", "remaining_lease": "60 years 02 months", "resale_price": "450000"}

    def test_transaction_and_criteria(self):
        flat = Transaction.from_csv_row(self.ROW)
        self.assertEqual(flat.lease_months, 722)
        self.assertTrue(SearchCriteria({"towns": ["BEDOK"], "min_storey": 8}).matches(flat))
        self.assertFalse(SearchCriteria({"max_price": 400000}).matches(flat))
        self.assertTrue(SearchCriteria({"max_price": 400000}).matches(flat, skip="price"))

    def test_bad_row_is_rejected(self):
        self.assertIsNone(Transaction.from_csv_row({**self.ROW, "resale_price": "abc"}))

    def test_result_store_crud(self):
        store = JsonResultStore(os.path.join(tempfile.mkdtemp(), "results.json"))
        store.load()
        entry = {"query_id": "q1", "query": "x", "criteria": {"towns": ["BEDOK"]}, "result": {"label": "Achievable"}}
        self.assertIsNone(store.save(entry))
        self.assertEqual(len(store.find(town="bedok")), 1)
        self.assertIsNone(store.update_note("q1", "call agent"))
        self.assertIsNone(store.delete("q1"))
        self.assertEqual(store.get_all(), [])


if __name__ == "__main__":
    unittest.main()
