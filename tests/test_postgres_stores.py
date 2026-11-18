"""Tests for the PostgreSQL (Supabase) stores using a fake connection.
No real database and no API key needed.

Run only these tests: python -m tests.test_postgres_stores
"""
import unittest

from data_manager import (PostgresCacheStore, PostgresConnection, PostgresResultStore, StorageError,
                          StoreFactory)
from data_manager.users import PostgresUserStore, User
from tests.fake_db import FakeDb, connection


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

    def test_database_down_fails_with_messages(self):
        self.db.fail = True
        self.assertIn("Could not save the search to the Supabase database", self.store.save(sample()))
        self.assertIn("Could not delete", self.store.delete("aaa"))
        with self.assertRaises(StorageError) as raised:   # never an empty list that looks like "no searches"
            self.store.get_all()
        self.assertIn("Could not load past searches", str(raised.exception))
        with self.assertRaises(StorageError):
            self.store.find(town="punggol")

    def test_table_is_created_once_the_database_comes_back(self):
        db = FakeDb()
        db.fail = True
        store = PostgresResultStore(connection(db))
        self.assertIn("Could not connect to the Supabase database", store.load())
        db.fail = False
        self.assertIsNone(store.save(sample()))
        self.assertTrue(db.statements[0].startswith("CREATE TABLE IF NOT EXISTS past_searches"))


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


class PostgresUserStoreTests(unittest.TestCase):
    def setUp(self):
        self.db = FakeDb()
        self.store = PostgresUserStore(connection(self.db))
        self.assertEqual(self.store.load(), "")

    def test_add_get_update_delete(self):
        self.assertIsNone(self.store.add(User("marcus", "hash", "salt")))
        self.assertIn("already taken", self.store.add(User("Marcus", "hash2", "salt2")))
        user = self.store.get("MARCUS")
        self.assertEqual((user.username, user.password_hash, user.searches), ("marcus", "hash", []))
        self.assertIsNone(self.store.add_search("marcus", "q1"))
        self.assertEqual(self.store.search_ids("marcus"), {"q1"})
        self.assertIsNone(self.store.delete("marcus"))
        self.assertIsNone(self.store.get("marcus"))
        self.assertIn("No account", self.store.delete("marcus"))

    def test_database_down(self):
        self.db.fail = True
        self.assertIn("Could not create the account", self.store.add(User("marcus", "h", "s")))
        with self.assertRaises(StorageError):
            self.store.get("marcus")
        with self.assertRaises(StorageError):
            self.store.search_ids("marcus")


class StoreFactoryTests(unittest.TestCase):
    def test_always_uses_the_database(self):
        db = FakeDb()
        results, cache, users = StoreFactory.create(environ={"DATABASE_URL": "postgresql://x"},
                                                    connect=lambda url: db)
        self.assertIsInstance(results, PostgresResultStore)
        self.assertIsInstance(cache, PostgresCacheStore)
        self.assertIsInstance(users, PostgresUserStore)
        self.assertIsNone(results.save(sample()))
        self.assertIn("aaa", db.past)

    def test_no_url_fails_with_a_clear_message(self):
        results, cache, users = StoreFactory.create(environ={})
        self.assertIn("DATABASE_URL is not set", results.load())
        self.assertIn("DATABASE_URL is not set", results.save(sample()))
        self.assertIn("DATABASE_URL is not set", cache.save({"k": {}}))
        with self.assertRaises(StorageError):
            results.get_all()
        with self.assertRaises(StorageError):
            users.get("marcus")

    def test_unreachable_database_gives_a_warning(self):
        def broken(url):
            raise ConnectionError("refused")
        results, _, _ = StoreFactory.create(environ={"DATABASE_URL": "postgresql://x"}, connect=broken)
        self.assertIn("Could not connect to the Supabase database (refused)", results.load())
        self.assertIn("refused", results.save(sample()))

    def test_connection_is_not_opened_until_used(self):
        opened = []
        PostgresConnection("postgresql://x", connect=lambda url: opened.append(url))
        StoreFactory.create(environ={"DATABASE_URL": "postgresql://x"}, connect=lambda url: opened.append(url))
        self.assertEqual(opened, [])


if __name__ == "__main__":
    unittest.main()
