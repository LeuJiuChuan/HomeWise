"""Five tests for io_manager.py.

Run all tests: python -m tests.test_scripts
Run only these tests: python -m tests.io_manager_testscript
Run directly: python tests/io_manager_testscript.py

Typing is simulated by replacing input() with a fake one, and printed output
is captured so each test can check it.
"""
import builtins
import contextlib
import io
import sys
from pathlib import Path

if __name__ == "__main__" and not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from io_manager import ConsoleIO, Formatter, UserInterface

console = ConsoleIO()  # one ConsoleIO object, exactly as CliApp uses it


# ---------------------------------------------------------------------------
# Helper: pretend the user is typing, and capture what is printed
# ---------------------------------------------------------------------------

def run(func, inputs, *args):
    #Call func(*args) while feeding `inputs` to input() one at a time.

    #An item can be a string (typed, then Enter) or EOFError / KeyboardInterrupt
    #(simulates Ctrl+D / Ctrl+C). Returns (return_value, everything_printed).

    remaining = list(inputs)

    def fake_input(prompt=""):
        print(prompt, end="")
        if not remaining:
            raise EOFError
        item = remaining.pop(0)
        if item in (EOFError, KeyboardInterrupt):
            raise item
        print(item)
        return item

    real_input = builtins.input
    builtins.input = fake_input
    buffer = io.StringIO()
    try:
        with contextlib.redirect_stdout(buffer):
            value = func(*args)
    finally:
        builtins.input = real_input  # always put the real input() back
    return value, buffer.getvalue()


LONG_QUERY = "I want a 4 room flat in Punggol around 550k with a long lease"
WINDOW = ("2025-10", "2026-09")


# ---------------------------------------------------------------------------
# Test 1: Main menu input validation
# ---------------------------------------------------------------------------

def test_menu_validation():
    # Empty input -> warning; "5" and "abc" -> errors; then "1" is accepted
    value, out = run(console.get_menu_choice, ["", "5", "abc", "1"])
    assert value == "1"
    assert "[!] No option entered" in out
    assert out.count("[x] Please enter 1, 2, 3 or 4.") == 2

    # Spaces around a valid choice are ignored
    value, _ = run(console.get_menu_choice, ["  2  "])
    assert value == "2"

    # Ctrl+C quits (option 4) instead of crashing
    value, _ = run(console.get_menu_choice, [KeyboardInterrupt])
    assert value == "4"

    # ConsoleIO keeps the UserInterface contract; the interface itself cannot be created
    assert isinstance(console, UserInterface)
    try:
        UserInterface()
        assert False, "UserInterface should be abstract"
    except TypeError:
        pass


# ---------------------------------------------------------------------------
# Test 2: Buyer query validation (length, spacing, cancel)
# ---------------------------------------------------------------------------

def test_query_validation():
    # Too short -> error with character count, then a valid query is accepted
    value, out = run(console.prompt_query, ["4 room Punggol", LONG_QUERY])
    assert value == LONG_QUERY
    assert "(14/40 characters)" in out

    # Padding with spaces doesn't get past the 40-character minimum
    padded = "4 room" + " " * 50 + "Punggol"
    value, out = run(console.prompt_query, [padded, LONG_QUERY])
    assert value == LONG_QUERY
    assert "(14/40 characters)" in out

    # Every way of cancelling returns None
    for cancel in ["back", "Q", KeyboardInterrupt, EOFError]:
        value, _ = run(console.prompt_query, [cancel])
        assert value is None, f"expected None for {cancel!r}"


# ---------------------------------------------------------------------------
# Test 3: SQL injection input is treated as plain text
# ---------------------------------------------------------------------------

def test_sql_injection_input():
    # A classic SQL injection attempt, made long enough to pass the length check
    injection = "4 room in Punggol'; DROP TABLE resale_flats; -- OR '1'='1'"

    # The query comes back exactly as typed: plain text, nothing run, no crash
    value, _ = run(console.prompt_query, [injection])
    assert value == injection, "injection query was changed"
    assert isinstance(value, str), "injection query is not plain text"

    # A short injection attempt is still rejected by the length rule
    value, out = run(console.prompt_query, ["' OR 1=1 --", LONG_QUERY])
    assert value == LONG_QUERY, "short injection was accepted"
    assert "[x] Please give more detail" in out, "no error for short injection"

    # Injection typed into the past-search filters (town, flat type) is stored as plain text
    value, _ = run(console.prompt_past_filter,
                   ["PUNGGOL'; DROP TABLE searches; --", "' OR '1'='1"])
    assert value == {"town": "PUNGGOL'; DROP TABLE searches; --",
                     "flat_type": "' OR '1'='1"}, f"past filter gave {value}"

    # Injection text in the menu is just an invalid choice
    value, out = run(console.get_menu_choice, ["1; DROP TABLE users", "3"])
    assert value == "3", "menu accepted injection text"
    assert "[x] Please enter 1, 2, 3 or 4." in out, "no error for injection in menu"


# ---------------------------------------------------------------------------
# Test 4: Criteria are shown correctly and the buyer can confirm
# ---------------------------------------------------------------------------

def test_criteria_confirmation():
    criteria = {
        "towns": ["ANG MO KIO"],
        "flat_types": ["3 ROOM", "4 ROOM"],
        "min_storey": 0, "max_storey": None,       # 0 must not be skipped
        "min_lease_years": 50,
        "max_price": 350000,                       # max only -> "any to ..."
        "firm": ["town", "lease"],
        "unresolved": ["near MRT"],
    }

    # Exact readable lines, with firm/preference tags
    assert Formatter.criteria_lines(criteria) == [
        "Town: ANG MO KIO (firm)",
        "Flat type: 3 ROOM, 4 ROOM (preference)",
        "Storey: 0 to any (preference)",
        "Remaining lease: at least 50 years (firm)",
        "Price: any to $350,000 (preference)",
    ]

    # Invalid answer -> error and ask again, then "YES" confirms
    value, out = run(console.confirm_criteria, ["maybe", "YES"], criteria)
    assert value is True
    assert "  - Town: ANG MO KIO (firm)" in out
    assert "Not understood: near MRT" in out
    assert "[x] Please answer y or n." in out

    # "no" and Ctrl+C both cancel
    assert run(console.confirm_criteria, ["no"], criteria)[0] is False
    assert run(console.confirm_criteria, [KeyboardInterrupt], criteria)[0] is False


# ---------------------------------------------------------------------------
# Test 5: Search result display (full result and thin evidence)
# ---------------------------------------------------------------------------

def test_result_display():
    result = {
        "label": "Achievable", "confidence": 0.81, "match_count": 42,
        "price_range": {"p25": 300000, "p75": 340000, "median": 318000,
                        "min": 268000, "max": 349000,
                        "per_sqm_p25": 4310, "per_sqm_p75": 4980},
        "profile": {
            "common_flat_type": "3 ROOM", "common_flat_model": "New Generation",
            "common_town": "ANG MO KIO", "median_floor_area_sqm": 67.0,
            "median_lease_years": 54.0, "typical_storey_band": "07 TO 09",
            "representative": {"block": "406", "street_name": "ANG MO KIO AVE 10",
                               "storey_range": "07 TO 09", "floor_area_sqm": 67.0,
                               "remaining_lease": "54 years", "resale_price": 320000,
                               "month": "2026-06"},
            "summary": "",
        },
        "binding_constraint": None, "shortfall": None,
        "relaxation_triggered": False, "relaxation": [],
        "pros": [{"point": "Plenty of matching sales", "figure": "42 sales"}],
        "cons": [], "reasoning": "",
        "flags": ["Median remaining lease is under 60 years."], "caveats": [],
    }

    # Full result: key sections appear, money is formatted, disclaimer is last
    _, out = run(console.show_result, [], result, WINDOW)
    assert "Outcome: Achievable   (confidence 0.81)" in out
    assert "Price range: $300,000 to $340,000 (middle half), median $318,000" in out
    assert "Typical flat: 3 ROOM New Generation in ANG MO KIO, 67 sqm" in out
    assert "  - Plenty of matching sales [42 sales]" in out
    assert "Note: Median remaining lease is under 60 years." in out
    assert out.rstrip().endswith(ConsoleIO.DISCLAIMER)

    # Thin evidence: price range is hidden with an explanation
    result.update(label="Insufficient data", match_count=3, price_range=None)
    _, out = run(console.show_result, [], result, WINDOW)
    assert "Price range withheld" in out
    assert "Price range: $" not in out


def main():
    """Run the I/O tests and return a nonzero status if any test fails."""
    tests = [
        test_menu_validation,
        test_query_validation,
        test_sql_injection_input,
        test_criteria_confirmation,
        test_result_display,
    ]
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
    sys.exit(main())