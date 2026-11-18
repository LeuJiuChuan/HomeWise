"""Flask API tests using a temporary dataset and a scripted AI client."""

import csv
import os
import tempfile
import unittest

from ai_manager import AIManager, FakeClient
from web_app import WebApp, create_app
from data_manager import CsvTransactionLoader
from logic_manager import LogicManager
from tests.fake_db import fake_stores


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
        replies = [PARSE_REPLY, ANALYSIS_REPLY] * 3
        self.db, results, cache, users = fake_stores()
        self.ai = AIManager(FakeClient(replies), cache, sleep=lambda _: None)

        def make_app(config):
            return WebApp(config, self.ai, LogicManager(), results,
                          CsvTransactionLoader(self.data_path), users)

        self.app = create_app(app_factory=make_app)
        self.app.config.update(TESTING=True)
        self.client = self.app.test_client()

    def test_info_returns_dataset_metadata(self):
        response = self.client.get("/api/info")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["record_count"], 1)
        self.assertIn("BEDOK", response.json["towns"])
        self.assertEqual(response.headers["Cache-Control"], "no-store")

    def sign_up(self, username="marcus", password="password-one"):
        response = self.client.post("/api/register", json={"username": username, "password": password})
        self.assertEqual(response.status_code, 200)
        return {"Authorization": "Bearer " + response.json["token"]}

    def test_parse_and_search_workflow(self):
        auth = self.sign_up()
        query = "I want a four room flat in Bedok with a reasonable completed sale price."
        parsed = self.client.post("/api/parse", json={"query": query})

        self.assertEqual(parsed.status_code, 200)
        self.assertEqual(parsed.json["criteria"]["towns"], ["BEDOK"])

        searched = self.client.post("/api/search", json={
            "query": query, "criteria": parsed.json["criteria"],
        }, headers=auth)
        self.assertEqual(searched.status_code, 200)
        self.assertEqual(searched.json["entry"]["result"]["match_count"], 1)

        history = self.client.get("/api/history?town=bedok", headers=auth)
        self.assertEqual(history.status_code, 200)
        self.assertEqual(len(history.json["entries"]), 1)

        query_id = history.json["entries"][0]["query_id"]
        deleted = self.client.delete(f"/api/history/{query_id}", headers=auth)
        self.assertEqual(deleted.status_code, 200)
        self.assertEqual(self.client.get("/api/history", headers=auth).json["entries"], [])

    def test_guest_searches_are_not_saved_and_users_are_separate(self):
        query = "I want a four room flat in Bedok with a reasonable completed sale price."
        criteria = self.client.post("/api/parse", json={"query": query}).json["criteria"]
        guest = self.client.post("/api/search", json={"query": query, "criteria": criteria})
        self.assertEqual(guest.status_code, 200)                       # guests can still search
        self.assertEqual(self.client.get("/api/history").json["entries"], [])
        marcus = self.sign_up()
        self.assertEqual(self.client.get("/api/history", headers=marcus).json["entries"], [])
        self.client.post("/api/search", json={"query": query, "criteria": criteria}, headers=marcus)
        ethan = self.sign_up("ethan", "password-two")
        self.assertEqual(len(self.client.get("/api/history", headers=marcus).json["entries"]), 1)
        self.assertEqual(self.client.get("/api/history", headers=ethan).json["entries"], [])
        entry_id = self.client.get("/api/history", headers=marcus).json["entries"][0]["query_id"]
        self.assertEqual(self.client.delete(f"/api/history/{entry_id}", headers=ethan).status_code, 404)

    def test_login_errors(self):
        self.sign_up()
        wrong = self.client.post("/api/login", json={"username": "marcus", "password": "nope-nope"})
        right = self.client.post("/api/login", json={"username": "Marcus", "password": "password-one"})
        bad = self.client.post("/api/register", json={"username": "x", "password": "short"})
        expired = self.client.get("/api/history", headers={"Authorization": "Bearer made-up"})
        self.assertEqual(wrong.status_code, 401)
        self.assertEqual(right.status_code, 200)
        self.assertEqual(bad.status_code, 422)
        self.assertEqual(expired.status_code, 401)

    def test_register_enforces_username_and_password_rules(self):
        def error_for(username, password):
            response = self.client.post("/api/register", json={"username": username, "password": password})
            return response.status_code, response.json.get("error", "")

        self.assertIn("too short (3/4", error_for("abc", "goodpass1")[1])
        self.assertIn("too long (21/20", error_for("a" * 21, "goodpass1")[1])
        self.assertIn("only use letters, numbers and _", error_for("marcus tan", "goodpass1")[1])
        self.assertIn("only use letters, numbers and _", error_for("marcus@x", "goodpass1")[1])
        self.assertIn("Password is too short (7/8", error_for("abcd", "p" * 7)[1])
        self.assertIn("Password is too long (21/20", error_for("abcd", "p" * 21)[1])
        self.assertIn("cannot contain spaces", error_for("abcd", "has space1")[1])
        self.assertEqual(error_for("abcd", "p" * 8)[0], 200)          # 4-character username, 8-character password
        self.assertEqual(error_for("marcus_tan", "p" * 20)[0], 200)   # 20-character password

    def test_sign_up_rules_come_from_the_server(self):
        rules = self.client.get("/api/account-rules").json
        self.assertEqual(rules["min_username_length"], 4)
        self.assertEqual(rules["max_password_length"], 20)
        self.assertIn("4-20 characters. Letters, numbers and _ only", rules["username_rule"])
        page = self.client.get("/").get_data(as_text=True)
        self.assertIn("/api/account-rules", page)
        self.assertNotIn("4-20 characters", page)                # not hard-coded in the page any more

    def test_login_is_locked_after_five_wrong_passwords(self):
        self.sign_up()
        codes = [self.client.post("/api/login", json={"username": "marcus", "password": "wrong-pass"}).status_code
                 for _ in range(5)]
        self.assertEqual(codes, [401, 401, 401, 401, 429])
        locked = self.client.post("/api/login", json={"username": "marcus", "password": "password-one"})
        self.assertEqual(locked.status_code, 429)
        self.assertIn("Too many failed attempts", locked.json["error"])

    def test_change_password_and_delete_account(self):
        auth = self.sign_up()
        wrong = self.client.post("/api/account/password", json={"current": "nope-nope1", "new": "password-two"}, headers=auth)
        short = self.client.post("/api/account/password", json={"current": "password-one", "new": "short"}, headers=auth)
        good = self.client.post("/api/account/password", json={"current": "password-one", "new": "password-two"}, headers=auth)
        self.assertEqual((wrong.status_code, short.status_code, good.status_code), (403, 422, 200))
        relogin = self.client.post("/api/login", json={"username": "marcus", "password": "password-two"})
        self.assertEqual(relogin.status_code, 200)
        guest = self.client.post("/api/account/delete", json={"password": "password-two"})
        self.assertEqual(guest.status_code, 403)
        deleted = self.client.post("/api/account/delete", json={"password": "password-two"}, headers=auth)
        self.assertEqual(deleted.status_code, 200)
        gone = self.client.post("/api/login", json={"username": "marcus", "password": "password-two"})
        self.assertEqual(gone.status_code, 401)
        self.assertEqual(self.client.get("/api/history", headers=auth).status_code, 401)  # session ended

    def test_database_down_search_is_not_saved_and_history_fails(self):
        auth = self.sign_up()
        query = "I want a four room flat in Bedok with a reasonable completed sale price."
        criteria = self.client.post("/api/parse", json={"query": query}).json["criteria"]
        self.db.fail = True   # Supabase unreachable from here on

        searched = self.client.post("/api/search", json={"query": query, "criteria": criteria}, headers=auth)
        self.assertEqual(searched.status_code, 200)                     # the result is still shown...
        self.assertIn("not saved to your past searches", searched.json["save_error"])  # ...with a prompt
        self.assertEqual(self.db.past, {})

        history = self.client.get("/api/history", headers=auth)
        self.assertEqual(history.status_code, 503)
        self.assertIn("Supabase database", history.json["error"])
        login = self.client.post("/api/login", json={"username": "marcus", "password": "password-one"})
        self.assertIn("Supabase database", login.json["error"])
        self.assertEqual(self.client.get("/api/history").json["entries"], [])   # guests: nothing to load

    def test_info_reports_an_unconfigured_database(self):
        from data_manager import StoreFactory
        results, cache, users = StoreFactory.create(environ={})   # no DATABASE_URL

        def make_app(config):
            return WebApp(config, AIManager(FakeClient([]), cache, sleep=lambda _: None), LogicManager(),
                          results, CsvTransactionLoader(self.data_path), users)

        client = create_app(app_factory=make_app).test_client()
        info = client.get("/api/info").json
        self.assertEqual(info["storage"], "Supabase database (not connected)")
        self.assertTrue(any("DATABASE_URL is not set" in w for w in info["warnings"]))
        register = client.post("/api/register", json={"username": "marcus", "password": "password-one"})
        self.assertEqual(register.status_code, 422)
        self.assertIn("DATABASE_URL is not set", register.json["error"])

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
