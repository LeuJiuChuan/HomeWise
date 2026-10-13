"""Fake bad AI replies and verify three calls before the CLI reprompts.

Run: python test_ai_retry.py
No API key is needed: Gemini calls, waits and file access are mocked.
Three calls means the first attempt plus two retries, not four calls.
"""

import contextlib
import io
import json
from unittest.mock import Mock, call, patch

import ai_manager
import data_manager
import io_manager
import main as app


QUERY = "I want a 4 room flat in Punggol around 550k with a long lease"
VOCABULARY = {"towns": ["PUNGGOL"], "flat_types": ["4 ROOM"]}


def check_reprompt(response, expected_error, expected_waits):
    """Run the real menu/search loop with a consistently failing AI transport."""
    record = {
        "month": "2026-09",
        "month_index": data_manager.month_to_index("2026-09"),
        "town": "PUNGGOL",
        "flat_type": "4 ROOM",
        "storey_range": "07 TO 09",
    }
    cache = {}
    results = [{"query": "An earlier saved search"}]
    output = io.StringIO()
    inputs = iter(["1", QUERY, "back", "3"])
    events = []
    attempts = 0

    def fake_input(prompt):
        if prompt == "> ":
            events.append(("query", attempts))
            if attempts:
                assert "Please try again." in output.getvalue(), "Missing retry message"
        try:
            return next(inputs)
        except StopIteration:
            raise AssertionError(f"Unexpected extra user prompt: {prompt}") from None

    def fake_gemini(prompt):
        nonlocal attempts
        attempts += 1
        events.append(("attempt", attempts))
        label = "Loading" if attempts == 1 else f"Retrying({attempts - 1})"
        assert output.getvalue().endswith(label + "...\n"), "Wrong AI status before call"
        return response

    def fake_sleep(seconds):
        events.append(("wait", seconds))
        assert output.getvalue().endswith(f"Retrying({attempts})...\n"), (
            "Retry status should be shown before the backoff wait"
        )

    with (
        contextlib.redirect_stdout(output),
        patch("builtins.input", side_effect=fake_input),
        patch.object(app, "setup_logging"),
        patch.object(data_manager, "load_transactions", return_value=([record], "")),
        patch.object(data_manager, "load_cache", return_value=(cache, "")),
        patch.object(data_manager, "load_results", return_value=(results, "")),
        patch.object(ai_manager, "call_gemini", side_effect=fake_gemini) as gemini,
        patch.object(ai_manager.time, "sleep", side_effect=fake_sleep) as sleep,
        patch.object(ai_manager.logger, "warning"),
        patch.object(io_manager, "confirm_criteria") as confirm,
        patch.object(ai_manager, "analyse_results") as analyse,
        patch.object(data_manager, "save_results") as save_results,
        patch.object(data_manager, "save_cache") as save_cache,
    ):
        app.main()

    # Assert the literal limit, so changing MAX_ATTEMPTS would fail this test.
    assert gemini.call_count == 3, f"Expected 3 AI calls, got {gemini.call_count}"
    assert [event for event in events if event[0] != "wait"] == [
        ("query", 0),
        ("attempt", 1),
        ("attempt", 2),
        ("attempt", 3),
        ("query", 3),
    ], f"User was not reprompted immediately after three failures: {events}"
    assert sleep.call_args_list == [call(seconds) for seconds in expected_waits]
    if expected_waits:
        assert events == [
            ("query", 0),
            ("attempt", 1),
            ("wait", 3),
            ("attempt", 2),
            ("wait", 6),
            ("attempt", 3),
            ("query", 3),
        ], f"Incorrect API retry wait order: {events}"

    text = output.getvalue()
    assert text.count("Describe what you are looking for") == 2
    assert text.count("Could not understand the request right now") == 1
    assert expected_error in text, f"Missing failure reason: {text}"
    assert text.count("Loading...") == 1
    assert text.count("Retrying(1)...") == 1
    assert text.count("Retrying(2)...") == 1
    assert "Retrying(3)" not in text, "There is no fourth attempt"
    assert "Goodbye." in text, "Cancel after reprompt should return to the menu"
    assert cache == {}, "Failed responses must not be cached"
    assert results == [{"query": "An earlier saved search"}]
    confirm.assert_not_called()
    analyse.assert_not_called()
    save_results.assert_not_called()
    save_cache.assert_not_called()


def test_bad_json_reprompts_after_three_calls():
    """Unparseable text exhausts all attempts, then asks for another query."""
    check_reprompt(("This is deliberately not JSON", None), "response was not valid JSON", [])


def test_bad_schema_reprompts_after_three_calls():
    """Valid JSON with the wrong schema also exhausts all three attempts."""
    check_reprompt(('{"towns": "PUNGGOL"}', None), "response failed schema check", [])


def test_api_error_waits_then_reprompts_after_three_calls():
    """API errors wait 3 then 6 seconds, with no wait after the last call."""
    check_reprompt((None, "Gemini API error: simulated failure"), "simulated failure", [3, 6])


def test_third_response_succeeds_and_is_cached():
    """A valid final attempt is accepted and reused without another AI call."""
    criteria = {
        "towns": ["PUNGGOL"],
        "flat_types": ["4 ROOM"],
        "min_storey": None,
        "max_storey": None,
        "min_area": None,
        "max_area": None,
        "min_lease_years": None,
        "min_price": None,
        "max_price": 550000,
        "firm": ["town", "flat_type"],
        "unresolved": [],
    }
    cache = {}
    progress = Mock()
    with (
        patch.object(ai_manager, "call_gemini", side_effect=[
            ("Not JSON", None),
            ("{}", None),
            (json.dumps(criteria), None),
        ]) as gemini,
        patch.object(ai_manager.time, "sleep") as sleep,
        patch.object(ai_manager.logger, "warning"),
    ):
        assert ai_manager.parse_query(QUERY, VOCABULARY, cache, on_attempt=progress) == (criteria, None)
        assert gemini.call_count == 3
        assert progress.call_args_list == [call(1), call(2), call(3)]
        assert list(cache.values()) == [criteria]
        assert ai_manager.parse_query(QUERY, VOCABULARY, cache, on_attempt=progress) == (criteria, None)
        assert gemini.call_count == 3, "Cached success must not call Gemini again"
        assert progress.call_args_list == [call(1), call(2), call(3)], (
            "Cached success must not trigger the loading display"
        )
        sleep.assert_not_called()


def test_analysis_reports_all_three_attempts():
    """The second AI step reports retries through the same optional callback."""
    progress = Mock()
    with (
        patch.object(ai_manager, "call_gemini", return_value=("Bad analysis", None)) as gemini,
        patch.object(ai_manager.logger, "warning"),
    ):
        result, error = ai_manager.analyse_results({}, {"count": 0}, [], {}, on_attempt=progress)
    assert result is None
    assert error == "response was not valid JSON"
    assert gemini.call_count == 3
    assert progress.call_args_list == [call(1), call(2), call(3)]


def main():
    """Run plain function-based tests, returning a nonzero status on failure."""
    tests = [function for name, function in sorted(globals().items())
             if name.startswith("test_") and callable(function)]
    failures = 0
    for test in tests:
        try:
            test()
            print(f"PASS  {test.__name__}")
        except Exception as error:
            failures += 1
            print(f"FAIL  {test.__name__}: {type(error).__name__}: {error}")
    print(f"\n{len(tests) - failures}/{len(tests)} tests passed")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
