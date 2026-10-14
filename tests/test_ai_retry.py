"""Test failed AI responses and exception handling with no real API calls.

Run all tests: python -m tests.test_scripts
Run only these tests: python -m tests.test_ai_retry
Three attempts means the first call plus two retries.
"""

from unittest.mock import call, patch

import ai_manager
import io_manager
import main as app


QUERY = "I want a 4 room flat in Punggol around 550k with a long lease"
VOCABULARY = {"towns": ["PUNGGOL"], "flat_types": ["4 ROOM"]}


def check_failed_response(response, expected_error, expected_waits):
    """Give the AI manager the same bad response on every attempt."""
    cache = {}
    with (
        patch.object(ai_manager, "call_gemini", return_value=response) as gemini,
        patch.object(ai_manager.time, "sleep") as sleep,
        patch.object(ai_manager.logger, "warning"),
    ):
        criteria, error = ai_manager.parse_query(QUERY, VOCABULARY, cache)

    assert gemini.call_count == 3, "AI should be called exactly three times"
    assert criteria is None, "Bad responses should not produce search criteria"
    assert error.startswith(expected_error), f"Unexpected error: {error}"
    assert cache == {}, "Bad responses should not be cached"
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
    """Make the SDK raise an exception and let the real call_gemini handle it."""
    cache = {}
    with (
        patch.dict(ai_manager.os.environ, {"GEMINI_API_KEY": "test-key"}),
        patch("google.genai.Client") as client,
        patch.object(ai_manager.time, "sleep") as sleep,
        patch.object(ai_manager.logger, "warning"),
    ):
        generate = client.return_value.models.generate_content
        generate.side_effect = TimeoutError("Simulated timeout")
        criteria, error = ai_manager.parse_query(QUERY, VOCABULARY, cache)

    assert generate.call_count == 3, "API exceptions should trigger retries"
    assert criteria is None
    assert error == "Gemini API error: Simulated timeout"
    assert cache == {}
    assert sleep.call_args_list == [call(3), call(6)]


def test_failed_parse_requests_another_user_query():
    """After three failures, run_search returns the CLI's retry status."""
    results = []
    with (
        patch.object(ai_manager, "call_gemini", return_value=("Bad JSON", None)) as gemini,
        patch.object(ai_manager.logger, "warning"),
        patch.object(io_manager, "ai_progress"),
        patch.object(io_manager, "show_error") as show_error,
    ):
        status, saved_results = app.run_search(
            QUERY, [], VOCABULARY, {}, results, ("2026-09", "2026-09")
        )

    assert gemini.call_count == 3
    assert status == "retry", "The CLI should ask the user for another query"
    assert saved_results is results
    show_error.assert_called_once_with(
        "Could not understand the request right now "
        "(response was not valid JSON). Please try again."
    )


def main():
    tests = [
        test_bad_json_retries_three_times,
        test_bad_schema_retries_three_times,
        test_api_error_retries_with_three_and_six_second_waits,
        test_api_exception_is_caught_and_retried,
        test_failed_parse_requests_another_user_query,
    ]
    failures = 0
    for test in tests:
        try:
            test()
            print(f"PASS  {test.__name__}")
        except Exception as error:
            failures += 1
            print(f"FAIL  {test.__name__}: {error}")
    print(f"\n{len(tests) - failures}/{len(tests)} tests passed")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
