"""Tests for the login feature: accounts, password checks, prompts and per-user history.

Run with: python -m tests.test_scripts   (or directly: python tests/test_login.py)
No API or network needed; every test uses its own temporary folder.
"""
import contextlib
import io
import json
import os
import sys
import tempfile
from pathlib import Path

if __name__ == "__main__" and not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from data_manager.users import JsonUserStore
from io_manager import ConsoleIO
from logic_manager.auth import AccountRules, AuthService, LoginLimiter


def make_auth(folder):
    store = JsonUserStore(os.path.join(folder, "users.json"))
    store.load()
    return store, AuthService(store)


def run_io(method_name, answers):
    """Call a ConsoleIO method with scripted answers; returns (value, printed text)."""
    remaining = list(answers)

    def fake_reader(prompt):
        if not remaining:
            raise EOFError
        item = remaining.pop(0)
        if item in (EOFError, KeyboardInterrupt):
            raise item
        return item

    console = ConsoleIO(reader=fake_reader)
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        value = getattr(console, method_name)()
    return value, out.getvalue()


def test_register_then_login():
    with tempfile.TemporaryDirectory() as folder:
        store, auth = make_auth(folder)
        user, error = auth.register("Marcus", "correct-horse")
        assert error is None and user.username == "marcus"
        assert auth.login("MARCUS", "correct-horse")[0] is not None   # usernames not case-sensitive
        assert auth.login("marcus", "wrong-password") == (None, "Incorrect username or password.")
        assert auth.login("nobody", "correct-horse") == (None, "Incorrect username or password.")


def test_duplicate_username_rejected():
    with tempfile.TemporaryDirectory() as folder:
        _, auth = make_auth(folder)
        auth.register("marcus", "password-one")
        user, error = auth.register("Marcus", "password-two")
        assert user is None and "already taken" in error


def test_password_never_stored_and_accounts_persist():
    with tempfile.TemporaryDirectory() as folder:
        _, auth = make_auth(folder)
        auth.register("marcus", "correct-horse")
        saved = open(os.path.join(folder, "users.json"), encoding="utf-8").read()
        assert "correct-horse" not in saved
        assert json.loads(saved)["marcus"]["password_hash"]
        _, fresh_auth = make_auth(folder)                       # simulates a new run
        assert fresh_auth.login("marcus", "correct-horse")[0] is not None


def test_missing_or_corrupt_users_file():
    with tempfile.TemporaryDirectory() as folder:
        store, _ = make_auth(folder)                            # missing: no users, no crash
        assert store.get("marcus") is None
        path = os.path.join(folder, "users.json")
        with open(path, "w", encoding="utf-8") as file:
            file.write("{not json")
        store = JsonUserStore(path)
        warning = store.load()
        assert "unreadable" in warning and store.get("marcus") is None


def test_registration_prompt_validation():
    # bad username, short password, mismatch, then valid
    value, out = run_io("prompt_registration",
                        ["ab!c", "marcus", "short", "long-enough", "different", "long-enough", "long-enough"])
    assert value == ("marcus", "long-enough")
    assert "Username rules: 4-20 characters" in out              # rules shown before typing
    assert "Username can only use letters, numbers and _" in out
    assert "Password is too short (5/8 characters minimum)" in out
    assert "Passwords do not match" in out
    assert run_io("prompt_login", ["back"])[0] is None
    assert run_io("get_account_choice", ["", "9", "2"])[0] == "2"
    assert run_io("get_account_choice", [KeyboardInterrupt])[0] == "3"


def test_each_user_only_sees_own_searches():
    with tempfile.TemporaryDirectory() as folder:
        store, auth = make_auth(folder)
        auth.register("marcus", "password-one")
        auth.register("ethan", "password-two")
        assert store.add_search("marcus", "q-marcus") is None
        assert store.add_search("marcus", "q-marcus") is None      # adding twice keeps one copy
        store.add_search("ethan", "q-ethan")
        fresh, _ = make_auth(folder)                                # links survive a restart
        assert fresh.search_ids("marcus") == {"q-marcus"}
        assert fresh.search_ids("ethan") == {"q-ethan"}
        assert fresh.search_ids("nobody") == set()
        assert "No account" in fresh.add_search("nobody", "q")


def test_app_links_searches_to_the_signed_in_user():
    """Full search through the app (scripted AI, no API key): each user's history shows only their search."""
    import csv
    from ai_manager import AIManager, FakeClient
    from cli_app import CliApp
    from config import AppConfig
    from data_manager import CsvTransactionLoader, JsonCacheStore, JsonResultStore

    row = {"month": "2025-01", "town": "bedok", "flat_type": "4 room", "block": "1",
           "street_name": "ST", "storey_range": "07 TO 09", "floor_area_sqm": "90",
           "flat_model": "A", "lease_commence_date": "1990",
           "remaining_lease": "60 years 02 months", "resale_price": "450000"}
    parse_reply = {"towns": ["BEDOK"], "flat_types": ["4 ROOM"], "min_storey": None,
                   "max_storey": None, "min_area": None, "max_area": None,
                   "min_lease_years": None, "min_price": None, "max_price": None,
                   "firm": ["town"], "unresolved": []}
    analysis_reply = {"binding_constraint": {"criterion": "none", "explanation": "One sale."},
                      "profile_summary": "One recent sale.",
                      "pros": [{"point": "A match exists", "figure": "1 sale"}], "cons": [],
                      "confidence": 0.8, "reasoning": "Based on one completed sale."}
    with tempfile.TemporaryDirectory() as folder:
        data_path = os.path.join(folder, "flats.csv")
        with open(data_path, "w", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(file, fieldnames=row)
            writer.writeheader()
            writer.writerow(row)
        ai = AIManager(FakeClient([parse_reply, analysis_reply] * 2),
                       JsonCacheStore(os.path.join(folder, "cache.json")), sleep=lambda _: None)
        users = JsonUserStore(os.path.join(folder, "users.json"))
        app = CliApp(AppConfig(folder), io=ConsoleIO(reader=lambda _: ""), ai=ai,
                     store=JsonResultStore(os.path.join(folder, "results.json")),
                     loader=CsvTransactionLoader(data_path), users=users)
        assert app.start() is None
        app.auth.register("marcus", "password-one")
        app.auth.register("ethan", "password-two")
        query = "I want a 4 room flat in Bedok with a reasonable lease left"
        for name in ("marcus", "ethan"):
            app.current_user = name
            parsed = app.parse(query)
            app.search(query, parsed["criteria"])
        app.current_user = "marcus"
        marcus_history = app.history("", "")
        app.current_user = "ethan"
        ethan_history = app.history("", "")
        assert len(marcus_history) == 1 and len(ethan_history) == 1
        assert marcus_history[0]["query_id"] != ethan_history[0]["query_id"]
        assert users.search_ids("marcus") == {marcus_history[0]["query_id"]}
        assert app.delete_account("marcus", "password-one") is None
        assert all(e["query_id"] != marcus_history[0]["query_id"] for e in app.store.get_all())
        assert len(app.history("", "", username="ethan")) == 1           # other users untouched


def test_username_errors_say_exactly_what_is_wrong():
    with tempfile.TemporaryDirectory() as folder:
        _, auth = make_auth(folder)
        assert "too short (3/4" in auth.register("abc", "password-one")[1]
        assert auth.register("abcd", "password-one")[1] is None             # 4 is allowed
        assert "too long (21/20" in auth.register("a" * 21, "password-one")[1]
        assert "no spaces or symbols" in auth.register("marcus tan", "password-one")[1]
        assert "no spaces or symbols" in auth.register("marcus@tan", "password-one")[1]
        assert auth.register("marcus_tan99", "password-one")[1] is None
    _, out = run_io("prompt_registration", ["abc", "a" * 21, "ok_name", "long-enough", "long-enough"])
    assert "too short (3/4" in out and "too long (21/20" in out


def test_password_must_be_8_to_20_characters():
    with tempfile.TemporaryDirectory() as folder:
        _, auth = make_auth(folder)
        assert "too short (7/8" in auth.register("marcus", "a" * 7)[1]
        assert "too long (21/20" in auth.register("marcus", "a" * 21)[1]
        assert auth.register("marcus", "a" * 20)[1] is None                  # 20 is allowed
        assert auth.register("ethan", "a" * 8)[1] is None                    # 8 is allowed
    value, out = run_io("prompt_registration", ["marcus", "a" * 21, "good-pass1", "good-pass1"])
    assert value == ("marcus", "good-pass1") and "Password is too long (21/20" in out


def test_login_locks_after_five_failed_attempts():
    with tempfile.TemporaryDirectory() as folder:
        store = JsonUserStore(os.path.join(folder, "users.json"))
        store.load()
        now = [1000.0]
        auth = AuthService(store, limiter=LoginLimiter(clock=lambda: now[0]))
        auth.register("marcus", "password-one")
        for _ in range(4):
            assert auth.login("marcus", "wrong-pass")[1] == "Incorrect username or password."
        assert "Too many failed attempts. Try again in 60 seconds." == auth.login("marcus", "wrong-pass")[1]
        assert "Too many" in auth.login("marcus", "password-one")[1]       # even the right password waits
        now[0] += 61
        assert auth.login("marcus", "password-one")[0] is not None         # unlocked after a minute
        assert auth.login("ethan", "x" * 8)[1] == "Incorrect username or password."  # others unaffected


def test_change_password_and_delete_account():
    with tempfile.TemporaryDirectory() as folder:
        store, auth = make_auth(folder)
        auth.register("marcus", "password-one")
        assert auth.change_password("marcus", "wrong-pass", "password-two") == "Current password is incorrect."
        assert "too short" in auth.change_password("marcus", "password-one", "short")
        assert "different" in auth.change_password("marcus", "password-one", "password-one")
        assert auth.change_password("marcus", "password-one", "password-two") is None
        assert auth.login("marcus", "password-one")[0] is None
        assert auth.login("marcus", "password-two")[0] is not None
        store.add_search("marcus", "q1")
        assert store.search_ids("marcus") == {"q1"}                          # searches kept after a change
        assert auth.delete_account("marcus", "wrong-pass") == "Password is incorrect."
        assert auth.delete_account("marcus", "password-two") is None
        assert store.get("marcus") is None


def test_rules_are_defined_once():
    rules = AccountRules()
    assert rules.to_dict()["min_username_length"] == 4 and rules.to_dict()["max_password_length"] == 20
    with tempfile.TemporaryDirectory() as folder:
        _, auth = make_auth(folder)
        assert auth.rules.username_problem("abc") == rules.username_problem("abc")
    _, out = run_io("prompt_registration", ["abcd", "back"])
    assert rules.username_rule in out                                      # the CLI shows the same text


def test_account_settings_prompts():
    assert run_io("get_account_settings_choice", ["", "7", "1"])[0] == "1"
    assert run_io("get_account_settings_choice", [KeyboardInterrupt])[0] == "3"   # Ctrl+C = back
    value, out = run_io("prompt_password_change", ["old-password", "short", "new-password", "new-password"])
    assert value == ("old-password", "new-password") and "too short" in out
    value, out = run_io("confirm_account_deletion", ["no"])
    assert value is None and "Account not deleted" in out
    assert run_io("confirm_account_deletion", ["DELETE", "my-password"])[0] == "my-password"


if __name__ == "__main__":
    failures = 0
    for name, test in sorted(globals().items()):
        if name.startswith("test_") and callable(test):
            try:
                test()
                print(f"PASS  {name}")
            except Exception as error:  # noqa: BLE001
                failures += 1
                print(f"FAIL  {name}: {type(error).__name__}: {error}")
    sys.exit(1 if failures else 0)
