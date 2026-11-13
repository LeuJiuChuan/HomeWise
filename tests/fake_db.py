"""An in-memory stand-in for the Supabase database, so tests need no real database.

It understands only the few SQL statements the Postgres stores send. Set `db.fail = True`
to simulate the database being unreachable.
"""
from data_manager import PostgresCacheStore, PostgresConnection, PostgresResultStore
from data_manager.users import PostgresUserStore


class FakeCursor:
    def __init__(self, db):
        self.db, self.rows, self.rowcount, self.description = db, [], 0, None

    def __enter__(self): return self
    def __exit__(self, *args): return False

    def fetchall(self): return self.rows

    def execute(self, sql, params=()):
        db = self.db
        if db.fail:
            raise ConnectionError("db down")
        s = " ".join(sql.split())
        db.statements.append(s)
        if s.startswith("CREATE TABLE"):
            return
        if "past_searches" in s:
            self._past(s, params)
        elif "app_users" in s:
            self._users(s, params)
        else:
            self._cache(s, params)

    def _past(self, s, params):
        table = self.db.past
        if s.startswith("INSERT"):
            qid, text, criteria, result, note = params
            old = table.pop(qid, None) or {}   # re-inserted at the end, like created_at = now()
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

    def _users(self, s, params):
        table = self.db.users
        if s.startswith("INSERT"):
            name, password_hash, salt, created, searches = params
            if name not in table:
                table[name] = [name, password_hash, salt, created, searches]
                self.rowcount = 1
        elif s.startswith("SELECT"):
            row = table.get(params[0])
            self.rows, self.description = ([tuple(row)] if row else []), True
        elif s.startswith("UPDATE"):
            password_hash, salt, created, searches, name = params
            if name in table:
                table[name] = [name, password_hash, salt, created, searches]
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
        self.past, self.cache, self.users = {}, {}, {}
        self.fail = False
        self.statements: list[str] = []

    def cursor(self):
        return FakeCursor(self)


def connection(db: FakeDb) -> PostgresConnection:
    return PostgresConnection("postgresql://fake", connect=lambda url: db)


def fake_stores(db: FakeDb = None):
    """(db, result_store, cache_store, user_store) all sharing one fake database."""
    db = db or FakeDb()
    conn = connection(db)
    return db, PostgresResultStore(conn), PostgresCacheStore(conn), PostgresUserStore(conn)
