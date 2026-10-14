"""Test script for io_manager.py

Run it from the same folder as io_manager.py:
    python io_manager_testscript.py

No classes: each test is a plain function using assert.
Typing is simulated by replacing input() with a fake one,
and printed output is captured so it can be checked.
"""
import builtins
import contextlib
import io

import io_manager


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def run(func, inputs, *args):
    """Call func(*args) while pretending the user types each item in `inputs`.

    An item can be:
      - a string: typed by the user, then Enter
      - EOFError or KeyboardInterrupt: simulates Ctrl+D / Ctrl+C
    If the inputs run out, EOFError is raised (like the end of input).
    Returns (return_value, everything_printed).
    """
    remaining = list(inputs)

    def fake_input(prompt=""):
        print(prompt, end="")
        if not remaining:
            raise EOFError
        item = remaining.pop(0)
        if item in (EOFError, KeyboardInterrupt):
            raise item
        print(item)  # echo what was "typed", like a real terminal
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


def sample_criteria():
    """Criteria dict in the shape the AI Manager is expected to return."""
    return {
        "towns": ["ANG MO KIO"],
        "flat_types": ["3 ROOM", "4 ROOM"],
        "min_storey": 7, "max_storey": None,
        "min_area": 60.0, "max_area": None,
        "min_lease_years": 50,
        "min_price": 260000, "max_price": 350000,
        "firm": ["town", "lease"],
        "unresolved": [],
    }


def sample_result():
    """Full result dict in the shape the Logic Manager is expected to return."""
    return {
        "label": "Achievable",
        "confidence": 0.81,
        "match_count": 42,
        "price_range": {"p25": 300000, "p75": 340000, "median": 318000,
                        "min": 268000, "max": 349000,
                        "per_sqm_p25": 4310, "per_sqm_p75": 4980},
        "profile": {
            "common_flat_type": "3 ROOM", "common_flat_model": "New Generation",
            "common_town": "ANG MO KIO", "median_floor_area_sqm": 67.0,
            "median_lease_years": 54.0, "typical_storey_band": "07 TO 09",
            "representative": {"block": "406", "street_name": "ANG MO KIO AVE 10",
                               "storey_range": "07 TO 09", "floor_area_sqm": 67.0,
                               "remaining_lease": "54 years 03 months",
                               "resale_price": 320000, "month": "2026-06"},
            "summary": "Most matches are older 3-room flats.",
        },
        "binding_constraint": None,
        "shortfall": None,
        "relaxation_triggered": False,
        "relaxation": [],
        "pros": [{"point": "Plenty of matching sales", "figure": "42 sales"}],
        "cons": [{"point": "Mostly 3-room", "figure": "35 of 42"}],
        "reasoning": "Price and lease pull against each other.",
        "flags": ["Median remaining lease is under 60 years."],
        "caveats": [],
    }


WINDOW = ("2025-10", "2026-09")


# ---------------------------------------------------------------------------
# Tests: small helpers
# ---------------------------------------------------------------------------

def test_format_money():
    assert io_manager.format_money(350000) == "$350,000"
    assert io_manager.format_money(1234567.89) == "$1,234,568"  # rounded
    assert io_manager.format_money(0) == "$0"
    assert io_manager.format_money(None) == "n/a"


def test_read_line_normal():
    value, _ = run(io_manager.read_line, ["hello"], "> ")
    assert value == "hello"


def test_read_line_ctrl_c_and_eof():
    value, _ = run(io_manager.read_line, [KeyboardInterrupt], "> ")
    assert value is None
    value, _ = run(io_manager.read_line, [EOFError], "> ")
    assert value is None


def test_show_message_warning_error():
    _, out = run(io_manager.show_message, [], "hi")
    assert out == "hi\n"
    _, out = run(io_manager.show_warning, [], "careful")
    assert out == "[!] careful\n"
    _, out = run(io_manager.show_error, [], "wrong")
    assert out == "[x] wrong\n"


def test_show_welcome():
    _, out = run(io_manager.show_welcome, [], WINDOW, 25472)
    assert "AI HDB Resale Price Advisor" in out
    assert "25,472 resale transactions from 2025-10 to 2026-09" in out
    assert io_manager.DISCLAIMER in out


# ---------------------------------------------------------------------------
# Tests: menu
# ---------------------------------------------------------------------------

def test_menu_valid_choice():
    value, _ = run(io_manager.get_menu_choice, ["2"])
    assert value == "2"


def test_menu_strips_spaces():
    value, _ = run(io_manager.get_menu_choice, ["  3  "])
    assert value == "3"


def test_menu_empty_then_invalid_then_valid():
    value, out = run(io_manager.get_menu_choice, ["", "5", "abc", "1"])
    assert value == "1"
    assert "[!] No option entered" in out       # empty input -> warning
    assert out.count("[x] Please enter 1, 2 or 3.") == 2  # "5" and "abc" -> errors


def test_menu_ctrl_c_quits():
    value, _ = run(io_manager.get_menu_choice, [KeyboardInterrupt])
    assert value == "3"


# ---------------------------------------------------------------------------
# Tests: query prompt
# ---------------------------------------------------------------------------

LONG_QUERY = "I want a 4 room flat in Punggol around 550k with a long lease"


def test_query_accepts_long_enough():
    value, _ = run(io_manager.prompt_query, [LONG_QUERY])
    assert value == LONG_QUERY


def test_query_rejects_short_then_accepts():
    value, out = run(io_manager.prompt_query, ["4 room Punggol", LONG_QUERY])
    assert value == LONG_QUERY
    assert "(14/40 characters)" in out


def test_query_padding_with_spaces_does_not_count():
    padded = "4 room" + " " * 50 + "Punggol"   # long, but mostly spaces
    value, out = run(io_manager.prompt_query, [padded, LONG_QUERY])
    assert value == LONG_QUERY
    assert "(14/40 characters)" in out


def test_query_extra_spaces_are_cleaned():
    messy = "  I want   a 4 room flat in   Punggol around 550k with a long lease  "
    value, _ = run(io_manager.prompt_query, [messy])
    assert value == LONG_QUERY


def test_query_cancel():
    for cancel in ["back", "BACK", "q", KeyboardInterrupt, EOFError]:
        value, _ = run(io_manager.prompt_query, [cancel])
        assert value is None, f"expected None for {cancel!r}"


# ---------------------------------------------------------------------------
# Tests: criteria
# ---------------------------------------------------------------------------

def test_criteria_lines_full():
    lines = io_manager.format_criteria_lines(sample_criteria())
    assert lines == [
        "Town: ANG MO KIO (firm)",
        "Flat type: 3 ROOM, 4 ROOM (preference)",
        "Storey: 7 to any (preference)",
        "Floor area (sqm): 60 to any (preference)",
        "Remaining lease: at least 50 years (firm)",
        "Price: $260,000 to $350,000 (preference)",
    ]


def test_criteria_lines_empty():
    assert io_manager.format_criteria_lines({}) == []


def test_criteria_lines_zero_is_not_skipped():
    lines = io_manager.format_criteria_lines({"min_storey": 0, "max_storey": 5})
    assert lines == ["Storey: 0 to 5 (preference)"]


def test_criteria_lines_price_max_only():
    lines = io_manager.format_criteria_lines({"max_price": 500000, "firm": ["price"]})
    assert lines == ["Price: any to $500,000 (firm)"]


def test_confirm_yes_and_no():
    for answer, expected in [("y", True), ("YES", True), (" n ", False), ("No", False)]:
        value, _ = run(io_manager.confirm_criteria, [answer], sample_criteria())
        assert value is expected, f"{answer!r} should give {expected}"


def test_confirm_invalid_then_yes():
    value, out = run(io_manager.confirm_criteria, ["maybe", "", "y"], sample_criteria())
    assert value is True
    assert out.count("[x] Please answer y or n.") == 2


def test_confirm_ctrl_c_is_no():
    value, _ = run(io_manager.confirm_criteria, [KeyboardInterrupt], sample_criteria())
    assert value is False


def test_confirm_shows_criteria_and_unresolved():
    criteria = sample_criteria()
    criteria["unresolved"] = ["near MRT", "quiet area"]
    _, out = run(io_manager.confirm_criteria, ["y"], criteria)
    assert "  - Town: ANG MO KIO (firm)" in out
    assert "Not understood: near MRT; quiet area" in out


# ---------------------------------------------------------------------------
# Tests: results
# ---------------------------------------------------------------------------

def test_result_full():
    _, out = run(io_manager.show_result, [], sample_result(), WINDOW)
    assert "Outcome: Achievable   (confidence 0.81)" in out
    assert "Flats matched: 42 sales, 2025-10 to 2026-09" in out
    assert "Price range: $300,000 to $340,000 (middle half), median $318,000" in out
    assert "per sqm $4,310 to $4,980" in out
    assert "Typical flat: 3 ROOM New Generation in ANG MO KIO, 67 sqm" in out
    assert "Representative sale: Blk 406 ANG MO KIO AVE 10" in out
    assert "Pros:" in out and "Trade-offs:" in out
    assert "  - Plenty of matching sales [42 sales]" in out
    assert "Note: Median remaining lease is under 60 years." in out
    assert out.rstrip().endswith(io_manager.DISCLAIMER)


def test_result_thin_evidence_hides_price():
    result = sample_result()
    result.update(label="Insufficient data", match_count=3, price_range=None)
    _, out = run(io_manager.show_result, [], result, WINDOW)
    assert "Price range withheld" in out
    assert "Price range: $" not in out


def test_result_no_matches_shows_relaxation():
    result = sample_result()
    result.update(
        label="No matches", match_count=0, price_range=None, profile=None,
        pros=[], cons=[], flags=[],
        binding_constraint={"criterion": "price",
                            "explanation": "Budget is below every matching sale.",
                            "matches_if_relaxed": 37},
        shortfall=45000,
        relaxation_triggered=True,
        relaxation=[{"criterion": "price", "matches_if_relaxed": 37},
                    {"criterion": "lease", "matches_if_relaxed": 4}],
    )
    _, out = run(io_manager.show_result, [], result, WINDOW)
    assert "Price range withheld" not in out   # 0 matches, so no withheld message
    assert "Limiting requirement: price" in out
    assert "Dropping it alone would give 37 matching sales." in out
    assert "Budget shortfall: about $45,000" in out
    assert "  - lease: 4" in out
    assert "Typical flat" not in out
    assert "Pros:" not in out


# ---------------------------------------------------------------------------
# Tests: past searches
# ---------------------------------------------------------------------------

def test_past_filter_values():
    value, out = run(io_manager.prompt_past_filter, ["  PUNGGOL ", " 4 ROOM  "])
    assert value == {"town": "PUNGGOL", "flat_type": "4 ROOM"}
    assert out.count("Filter by") == 2
    assert "Filter by outcome" not in out


def test_past_filter_blank_values():
    for inputs, expected in [
        (["PUNGGOL", ""], {"town": "PUNGGOL", "flat_type": ""}),
        (["", "4 ROOM"], {"town": "", "flat_type": "4 ROOM"}),
        (["  ", "  "], {"town": "", "flat_type": ""}),
    ]:
        value, _ = run(io_manager.prompt_past_filter, inputs)
        assert value == expected


def test_past_filter_ctrl_c_gives_blanks():
    value, _ = run(io_manager.prompt_past_filter, [KeyboardInterrupt, EOFError])
    assert value == {"town": "", "flat_type": ""}


def test_summarise_criteria():
    assert io_manager.summarise_criteria(sample_criteria()) == (
        "ANG MO KIO | 3 ROOM, 4 ROOM | storey 7-any | min 60 sqm | "
        "lease 50+ yrs | $260,000 to $350,000"
    )
    assert io_manager.summarise_criteria({}) == ""
    assert io_manager.summarise_criteria({"max_storey": 9, "max_price": 350000}) == (
        "storey any-9 | any to $350,000"
    )
    assert io_manager.summarise_criteria({"min_price": 260000}) == "$260,000 to any"


def test_past_results_criteria_heading():
    entries = [{"query": LONG_QUERY, "criteria": sample_criteria(),
                "result": sample_result()}]
    _, out = run(io_manager.show_past_results, [], entries)
    assert (
        "1. ANG MO KIO | 3 ROOM, 4 ROOM | storey 7-any | min 60 sqm | "
        "lease 50+ yrs | $260,000 to $350,000\n"
    ) in out
    assert LONG_QUERY not in out


def test_past_results_empty():
    _, out = run(io_manager.show_past_results, [], [])
    assert "No saved searches match." in out


def test_past_results_list():
    thin = sample_result()
    thin.update(label="Insufficient data", match_count=3, price_range=None, confidence=0.62)
    long_query = "x" * 120
    entries = [{"query": LONG_QUERY, "result": sample_result()},
               {"query": long_query, "result": thin}]
    _, out = run(io_manager.show_past_results, [], entries)
    assert f"1. {LONG_QUERY}" in out
    assert "Achievable | 42 matches | median $318,000 | confidence 0.81" in out
    assert "2. " + "x" * 90 + "\n" in out                  # cut to 90 characters
    assert "median n/a | confidence 0.62" in out           # no price range -> n/a


def test_menu_validation():
    # Empty input -> warning; "5" and "abc" -> errors; then "1" is accepted
    value, out = run(io_manager.get_menu_choice, ["", "5", "abc", "1"])
    assert value == "1"
    assert "[!] No option entered" in out
    assert out.count("[x] Please enter 1, 2 or 3.") == 2

    # Spaces around a valid choice are ignored
    value, _ = run(io_manager.get_menu_choice, ["  2  "])
    assert value == "2"

    # Ctrl+C quits instead of crashing
    value, _ = run(io_manager.get_menu_choice, [KeyboardInterrupt])
    assert value == "3"

def test_query_validation():
    # Too short -> error with character count, then a valid query is accepted
    value, out = run(io_manager.prompt_query, ["4 room Punggol", LONG_QUERY])
    assert value == LONG_QUERY
    assert "(14/40 characters)" in out

    # Padding with spaces doesn't get past the 40-character minimum
    padded = "4 room" + " " * 50 + "Punggol"
    value, out = run(io_manager.prompt_query, [padded, LONG_QUERY])
    assert value == LONG_QUERY
    assert "(14/40 characters)" in out

    # Every way of cancelling returns None
    for cancel in ["back", "Q", KeyboardInterrupt, EOFError]:
        value, _ = run(io_manager.prompt_query, [cancel])
        assert value is None, f"expected None for {cancel!r}"

def test_sql_injection_input():
    # A classic SQL injection attempt, made long enough to pass the length check
    injection = "4 room in Punggol'; DROP TABLE resale_flats; -- OR '1'='1'"

    # The query comes back exactly as typed: plain text, nothing run, no crash
    value, _ = run(io_manager.prompt_query, [injection])
    assert value == injection
    assert isinstance(value, str)

    # A short injection attempt is still rejected by the length rule
    value, out = run(io_manager.prompt_query, ["' OR 1=1 --", LONG_QUERY])
    assert value == LONG_QUERY
    assert "[x] Please give more detail" in out

    # Injection typed into the past-search filters is stored as plain text
    value, _ = run(io_manager.prompt_past_filter,
                   ["PUNGGOL'; DROP TABLE searches; --", "' OR '1'='1"])
    assert value == {"town": "PUNGGOL'; DROP TABLE searches; --",
                     "flat_type": "' OR '1'='1"}

    # Injection text in the menu is just an invalid choice
    value, out = run(io_manager.get_menu_choice, ["1; DROP TABLE users", "3"])
    assert value == "3"
    assert "[x] Please enter 1, 2 or 3." in out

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
    assert io_manager.format_criteria_lines(criteria) == [
        "Town: ANG MO KIO (firm)",
        "Flat type: 3 ROOM, 4 ROOM (preference)",
        "Storey: 0 to any (preference)",
        "Remaining lease: at least 50 years (firm)",
        "Price: any to $350,000 (preference)",
    ]

    # Invalid answer -> error and ask again, then "YES" confirms
    value, out = run(io_manager.confirm_criteria, ["maybe", "YES"], criteria)
    assert value is True
    assert "  - Town: ANG MO KIO (firm)" in out
    assert "Not understood: near MRT" in out
    assert "[x] Please answer y or n." in out

    # "no" and Ctrl+C both cancel
    assert run(io_manager.confirm_criteria, ["no"], criteria)[0] is False
    assert run(io_manager.confirm_criteria, [KeyboardInterrupt], criteria)[0] is False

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
    _, out = run(io_manager.show_result, [], result, WINDOW)
    assert "Outcome: Achievable   (confidence 0.81)" in out
    assert "Price range: $300,000 to $340,000 (middle half), median $318,000" in out
    assert "Typical flat: 3 ROOM New Generation in ANG MO KIO, 67 sqm" in out
    assert "  - Plenty of matching sales [42 sales]" in out
    assert "Note: Median remaining lease is under 60 years." in out
    assert out.rstrip().endswith(io_manager.DISCLAIMER)

    # Thin evidence: price range is hidden with an explanation
    result.update(label="Insufficient data", match_count=3, price_range=None)
    _, out = run(io_manager.show_result, [], result, WINDOW)
    assert "Price range withheld" in out
    assert "Price range: $" not in out


# ---------------------------------------------------------------------------
# Runner
# ---------------------------------------------------------------------------

TESTS = [
    test_menu_validation,
    test_query_validation,
    test_sql_injection_input,
    test_criteria_confirmation,
    test_result_display,
    test_format_money,
    test_read_line_normal,
    test_read_line_ctrl_c_and_eof,
    test_show_message_warning_error,
    test_show_welcome,
    test_menu_valid_choice,
    test_menu_strips_spaces,
    test_menu_empty_then_invalid_then_valid,
    test_menu_ctrl_c_quits,
    test_query_accepts_long_enough,
    test_query_rejects_short_then_accepts,
    test_query_padding_with_spaces_does_not_count,
    test_query_extra_spaces_are_cleaned,
    test_query_cancel,
    test_criteria_lines_full,
    test_criteria_lines_empty,
    test_criteria_lines_zero_is_not_skipped,
    test_criteria_lines_price_max_only,
    test_confirm_yes_and_no,
    test_confirm_invalid_then_yes,
    test_confirm_ctrl_c_is_no,
    test_confirm_shows_criteria_and_unresolved,
    test_result_full,
    test_result_thin_evidence_hides_price,
    test_result_no_matches_shows_relaxation,
    test_past_filter_values,
    test_past_filter_blank_values,
    test_past_filter_ctrl_c_gives_blanks,
    test_summarise_criteria,
    test_past_results_criteria_heading,
    test_past_results_empty,
    test_past_results_list,
]


def main():
    passed = 0
    for test in TESTS:
        try:
            test()
            print(f"PASS  {test.__name__}")
            passed += 1
        except AssertionError as error:
            print(f"FAIL  {test.__name__}  {error}")
        except Exception as error:  # a crash inside io_manager
            print(f"ERROR {test.__name__}  {type(error).__name__}: {error}")
    print(f"\n{passed}/{len(TESTS)} tests passed")


if __name__ == "__main__":
    main()
