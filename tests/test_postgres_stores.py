"""Tests for the PostgreSQL (Supabase) stores using a fake connection.
No real database and no API key needed.

Run only these tests: python -m tests.test_postgres_stores
"""
import json
import os
import tempfile
import unittest

from data_manager import (JsonCacheStore, JsonResultStore, PostgresCacheStore, PostgresConnection,
                          PostgresResultStore, StoreFactory)


class FakeCursor:
    def __init__(self, db):
        self.db, self.rows, self.rowcount, self.description = db, [], 0, None

    def __enter__(self): return self
    def __exit__(self, *args): return False

    def fetchall(self): return self.rows

    def execute(self, sql, params=()):
        db = self.db
        if db.fail:
            raise RuntimeError("db down")
        s = " ".join(sql.split())
        if s.startswith("CREATE TABLE"):
            return
        if "past_searches" in s:
            self._past(s, params)
        else:
            self._cache(s, params)

    def _past(self, s, params):
        table = self.db.past
        if s.startswith("INSERT"):
            qid, text, criteria, result, note = params
            old = table.get(qid) or {}
            table[qid] = {"q": text, "c": criteria, "r": result, "n": note if note is not None else old.get("n")}
        elif s.startswith("SELECT COUNT"):
            self.rows, self.description = [(len(table),)], True
        elif s.startswith("SELECT query_id"):
            self.rows = [(k, v["q"], v["c"], v["r"], v["n"]) for k, v in table.items()]
            self.description = True
        elif s.startswith("UPDATE"):
            note, qid = params
            if qid in table:
                table[qid]["n"] = note
                self.rowcount = 1
        elif s.startswith("DELETE"):
            self.rowcount = 1 if table.pop(params[0], None) else 0

    def _cache(self, s, params):
        table = self.db.cache
        if s.startswith("INSERT"):
            table[params[0]] = params[1]
        elif s.startswith("SELECT COUNT"):
            self.rows, self.description = [(len(table),)], True
        elif s.startswith("SELECT cache_key"):
            self.rows, self.description = list(table.items()), True


class FakeDb:
    def __init__(self):
        self.past, self.cache, self.fail = {}, {}, False

    def cursor(self):
        return FakeCursor(self)


def connection(db):
    return PostgresConnection("postgresql://fake", connect=lambda url: db)


def sample(qid="aaa", query="3 room in punggol"):
    return {"query_id": qid, "query": query, "criteria": {"towns": ["PUNGGOL"]},
            "result": {"label": "Achievable", "match_count": 9}}


class PostgresResultStoreTests(unittest.TestCase):
    def setUp(self):
        self.db = FakeDb()
        self.store = PostgresResultStore(connection(self.db))
        self.assertEqual(self.store.load(), "")

    def test_save_and_read_back(self):
        self.assertIsNone(self.store.save(sample()))
        entry = self.store.get_all()[0]
        self.assertEqual(entry["query"], "3 room in punggol")
        self.assertEqual(entry["criteria"]["towns"], ["PUNGGOL"])

    def test_same_id_replaces(self):
        self.store.save(sample())
        self.store.save(sample(query="again"))
        self.assertEqual(len(self.store.get_all()), 1)

    def test_update_note(self):
        self.store.save(sample())
        self.assertIsNone(self.store.update_note("aaa", " viewing sat "))
        self.assertEqual(self.store.get_all()[0]["note"], "viewing sat")

    def test_update_missing(self):
        self.assertIn("No saved search", self.store.update_note("nope", "x"))

    def test_delete(self):
        self.store.save(sample())
        self.assertIsNone(self.store.delete("aaa"))
        self.assertEqual(self.store.get_all(), [])
        self.assertIn("No saved search", self.store.delete("aaa"))

    def test_find_is_inherited(self):
        self.store.save(sample())
        self.assertEqual(len(self.store.find(town="punggol")), 1)
        self.assertEqual(self.store.find(town="bishan"), [])

    def test_database_down_gives_messages_not_crashes(self):
        self.db.fail = True
        self.assertIn("Could not save", self.store.save(sample()))
        self.assertEqual(self.store.get_all(), [])
        self.assertIn("Could not delete", self.store.delete("aaa"))


class PostgresCacheStoreTests(unittest.TestCase):
    def setUp(self):
        self.db = FakeDb()
        self.store = PostgresCacheStore(connection(self.db))
        self.assertEqual(self.store.prepare(), "")

    def test_round_trip(self):
        self.assertIsNone(self.store.save({"k1": {"towns": ["BISHAN"]}}))
        cache, warning = self.store.load()
        self.assertEqual(warning, "")
        self.assertEqual(cache, {"k1": {"towns": ["BISHAN"]}})

    def test_save_only_writes_new_keys(self):
        self.store.save({"k1": {"a": 1}})
        self.db.cache["k1"] = "marker"
        self.store.save({"k1": {"a": 1}, "k2": {"b": 2}})
        self.assertEqual(self.db.cache["k1"], "marker")
        self.assertIn("k2", self.db.cache)

    def test_database_down(self):
        self.db.fail = True
        self.assertIn("Could not save", self.store.save({"k": {}}))
        self.assertIn("Could not read", self.store.load()[1])


class StoreFactoryTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.mkdtemp()
        self.results = os.path.join(folder, "results.json")
        self.cache = os.path.join(folder, "ai_cache.json")

    def test_no_url_uses_json(self):
        results, cache = StoreFactory.create(self.results, self.cache, environ={})
        self.assertIsInstance(results, JsonResultStore)
        self.assertIsInstance(cache, JsonCacheStore)

    def test_url_reachable_uses_database(self):
        db = FakeDb()
        results, cache = StoreFactory.create(self.results, self.cache,
                                             environ={"DATABASE_URL": "postgresql://x"},
                                             connect=lambda url: db)
        self.assertIsInstance(results, PostgresResultStore)
        self.assertIsInstance(cache, PostgresCacheStore)

    def test_unreachable_falls_back_to_json_with_a_warning(self):
        def broken(url):
            raise ConnectionError("refused")
        results, cache = StoreFactory.create(self.results, self.cache,
                                             environ={"DATABASE_URL": "postgresql://x"}, connect=broken)
        self.assertIsInstance(results, JsonResultStore)
        self.assertIsInstance(cache, JsonCacheStore)
        self.assertIn("Using the JSON files instead", results.load())
        self.assertIsNone(results.save(sample()))

    def test_existing_json_is_copied_in_on_first_use(self):
        with open(self.results, "w") as file:
            json.dump([sample("aaa"), sample("bbb", "second")], file)
        with open(self.cache, "w") as file:
            json.dump({"k1": {"x": 1}}, file)
        db = FakeDb()
        results, cache = StoreFactory.create(self.results, self.cache,
                                             environ={"DATABASE_URL": "postgresql://x"},
                                             connect=lambda url: db)
        self.assertEqual(len(results.get_all()), 2)
        self.assertEqual(cache.load()[0], {"k1": {"x": 1}})

    def test_import_does_not_repeat_when_tables_have_data(self):
        db = FakeDb()
        env = {"DATABASE_URL": "postgresql://x"}
        StoreFactory.create(self.results, self.cache, environ=env, connect=lambda url: db)
        PostgresResultStore(connection(db)).save(sample("ccc"))
        with open(self.results, "w") as file:
            json.dump([sample("old")], file)
        results, _ = StoreFactory.create(self.results, self.cache, environ=env, connect=lambda url: db)
        self.assertEqual([e["query_id"] for e in results.get_all()], ["ccc"])


if __name__ == "__main__":
    unittest.main()
