"""Test failed AI responses and exception handling with no real API calls.

Run all tests: python -m tests.test_scripts
Run only these tests: python -m tests.test_ai_retry
Three attempts means the first call plus two retries.
"""

from unittest.mock import MagicMock, Mock, call, patch

import ai_manager
from ai_manager import AIManager, FakeClient, GeminiClient
from logic_manager import LogicManager
from cli_app import CliApp
from config import AppConfig


QUERY = "I want a 4 room flat in Punggol around 550k with a long lease"
VOCABULARY = {"towns": ["PUNGGOL"], "flat_types": ["4 ROOM"]}
GOOD_PARSE = {"towns": ["PUNGGOL"], "flat_types": ["4 ROOM"], "min_storey": None, "max_storey": None,
              "min_area": None, "max_area": None, "min_lease_years": None, "min_price": None,
              "max_price": 550000, "firm": [], "unresolved": []}


class MemoryCacheStore:
    """Stands in for PostgresCacheStore: no database, and remembers what was saved."""

    def __init__(self, data=None):
        self.data = dict(data or {})

    def load(self):
        return dict(self.data), ""

    def save(self, cache):
        self.data = dict(cache)
        return None


def make_ai(client, sleep=None):
    """An AIManager with an in-memory cache and a fake sleep (tests never wait)."""
    store = MemoryCacheStore()
    ai = AIManager(client, store, sleep=sleep or Mock())
    ai.load_cache()
    return ai, store


def check_failed_response(response, expected_error, expected_waits):
    """Give the AI manager the same bad response on every attempt."""
    sleep = Mock()
    client = GeminiClient(api_key="test-key")
    with (
        patch.object(GeminiClient, "generate", return_value=response) as gemini,
        patch.object(ai_manager.logger, "warning"),
    ):
        ai, store = make_ai(client, sleep)
        criteria, error = ai.parse_query(QUERY, VOCABULARY)
        ai.save_cache()

    assert gemini.call_count == 3, "AI should be called exactly three times"
    assert criteria is None, "Bad responses should not produce search criteria"
    assert error.startswith(expected_error), f"Unexpected error: {error}"
    assert store.data == {}, "Bad responses should not be cached"
    assert sleep.call_args_list == [call(seconds) for seconds in expected_waits]


def test_bad_json_retries_three_times():
    check_failed_response(
        ("This is not JSON", None),
        "response was not valid JSON",
        [],
    )


def test_bad_schema_retries_three_times():
    # towns should be a list, not a string.
    check_failed_response(
        ('{"towns": "PUNGGOL"}', None),
        "response failed schema check",
        [],
    )


def test_api_error_retries_with_three_and_six_second_waits():
    check_failed_response(
        (None, "Gemini API error: simulated failure"),
        "Gemini API error: simulated failure",
        [3, 6],
    )


def test_api_exception_is_caught_and_retried():
    """Make the SDK raise an exception and let the real GeminiClient.generate handle it."""
    sleep = Mock()
    with (
        patch("google.genai.Client") as client,
        patch.object(ai_manager.logger, "warning"),
    ):
        generate = client.return_value.models.generate_content
        generate.side_effect = TimeoutError("Simulated timeout")
        ai, store = make_ai(GeminiClient(api_key="test-key"), sleep)
        criteria, error = ai.parse_query(QUERY, VOCABULARY)
        ai.save_cache()

    assert generate.call_count == 3, "API exceptions should trigger retries"
    assert criteria is None
    assert error == "Gemini API error: Simulated timeout"
    assert store.data == {}
    assert sleep.call_args_list == [call(3), call(6)]


def test_missing_api_key_is_reported_not_raised():
    """With no key (as in CI), the client returns an error instead of crashing."""
    text, error = GeminiClient(api_key="").generate("hello")
    assert text is None
    assert error == "GEMINI_API_KEY is not set."


def test_failed_parse_requests_another_user_query():
    """After three failures, CliApp.run_search returns the CLI's retry status."""
    console = MagicMock()               # stands in for ConsoleIO; ai_progress works as a with-block
    with (
        patch.object(GeminiClient, "generate", return_value=("Bad JSON", None)) as gemini,
        patch.object(ai_manager.logger, "warning"),
    ):
        ai, _ = make_ai(GeminiClient(api_key="test-key"))
        app = CliApp(AppConfig(), console, ai=ai, logic=LogicManager(), store=MagicMock(), loader=MagicMock())
        app._vocabulary = VOCABULARY     # normally set by app.start() from the CSV
        status = app.run_search(QUERY)

    assert gemini.call_count == 3
    assert status == "retry", "The CLI should ask the user for another query"
    console.show_error.assert_called_once_with(
        "Could not understand the request right now "
        "(response was not valid JSON). Please try again."
    )


# ---- FakeClient tests (Part 2): the AI layer works with a scripted client ----

def test_fake_client_succeeds_after_one_bad_reply():
    """LSP: FakeClient can replace GeminiClient; one bad reply, then a good one."""
    with patch.object(ai_manager.logger, "warning"):
        ai, store = make_ai(FakeClient(["not json", GOOD_PARSE]))
        criteria, error = ai.parse_query(QUERY, VOCABULARY)
        ai.save_cache()
    assert error is None
    assert criteria["towns"] == ["PUNGGOL"]
    assert len(store.data) == 1, "A good reply should be cached"


def test_cached_reply_is_reused_without_calling_the_client():
    client = FakeClient([GOOD_PARSE])
    ai, _ = make_ai(client)
    ai.parse_query(QUERY, VOCABULARY)
    criteria, error = ai.parse_query(QUERY, VOCABULARY)    # FakeClient has no replies left
    assert error is None and criteria["max_price"] == 550000
    assert len(client.prompts) == 1, "The second call should come from the cache"


def main():
    tests = [(name, func) for name, func in sorted(globals().items())
             if name.startswith("test_") and callable(func)]
    failures = 0
    for name, test in tests:
        try:
            test()
            print(f"PASS  {name}")
        except Exception as error:
            failures += 1
            print(f"FAIL  {name}: {error}")
    print(f"\n{len(tests) - failures}/{len(tests)} tests passed")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
