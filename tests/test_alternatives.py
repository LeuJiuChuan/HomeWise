"""Tests for suggesting alternative towns (no CSV, fixture file or API needed).

Run all tests: python -m tests.test_scripts
Run only these tests: python -m tests.test_alternatives
"""

from logic_manager import AlternativeTownAdvisor, LogicManager

CRITERIA = {
    "towns": ["BUKIT TIMAH"], "flat_types": ["5 ROOM"],
    "min_storey": 10, "max_storey": 20, "min_area": 100, "max_area": None,
    "min_lease_years": 70, "min_price": None, "max_price": 700_000,
    "unresolved": ["near MRT"], "firm": ["price"],
}
ALL_TOWNS = ["ANG MO KIO", "BEDOK", "BUKIT TIMAH", "WOODLANDS"]


def town(name, count, median_price):
    return {"town": name, "count": count, "median_price": median_price}


# ------------------------------------------------------------- trigger ---

def test_only_budget_unrealistic_and_no_matches_trigger():
    logic = LogicManager()
    assert logic.needs_alternatives("Budget unrealistic")
    assert logic.needs_alternatives("No matches")
    for label in ("Insufficient data", "Low confidence", "Achievable", "Tight but viable"):
        assert not logic.needs_alternatives(label), label


# ------------------------------------------------------------ searches ---

def test_searches_skip_the_towns_the_buyer_asked_for():
    searches = LogicManager().alternative_searches(CRITERIA, ALL_TOWNS)
    assert list(searches) == ["ANG MO KIO", "BEDOK", "WOODLANDS"], "order kept, own town left out"


def test_search_keeps_flat_type_size_lease_budget_and_drops_storey():
    bedok = LogicManager().alternative_searches(CRITERIA, ALL_TOWNS)["BEDOK"]
    assert bedok["towns"] == ["BEDOK"]
    assert bedok["flat_types"] == ["5 ROOM"]
    assert bedok["min_area"] == 100 and bedok["min_lease_years"] == 70
    assert bedok["max_price"] == 700_000
    assert bedok["min_storey"] is None and bedok["max_storey"] is None
    assert bedok["unresolved"] == [] and bedok["firm"] == []


def test_search_does_not_change_the_buyers_criteria():
    before = {key: (list(value) if isinstance(value, list) else value) for key, value in CRITERIA.items()}
    LogicManager().alternative_searches(CRITERIA, ALL_TOWNS)["BEDOK"]["flat_types"].append("3 ROOM")
    assert CRITERIA == before


# ---------------------------------------------------------------- pick ---

def test_pick_needs_enough_sales_and_a_median_within_budget():
    picked = LogicManager().pick_alternatives([
        town("BEDOK", 4, 500_000),          # too few sales
        town("ANG MO KIO", 30, 750_000),    # over budget
        town("WOODLANDS", 5, 650_000),      # exactly 5 sales: enough
        town("YISHUN", 0, None),            # nothing found
    ], CRITERIA)
    assert [p["town"] for p in picked] == ["WOODLANDS"]


def test_pick_orders_by_most_sales_then_cheapest_and_keeps_three():
    picked = LogicManager().pick_alternatives([
        town("A", 10, 600_000), town("B", 50, 690_000),
        town("C", 10, 550_000), town("D", 8, 500_000),
    ], CRITERIA)
    assert [p["town"] for p in picked] == ["B", "C", "A"]
    assert picked[0] == {"town": "B", "match_count": 50, "median_price": 690_000}


def test_pick_without_a_budget_only_checks_sales():
    picked = LogicManager().pick_alternatives([town("A", 6, 2_000_000)], {**CRITERIA, "max_price": None})
    assert [p["town"] for p in picked] == ["A"]


def test_pick_with_no_candidates_is_empty():
    assert LogicManager().pick_alternatives([], CRITERIA) == []


def test_note_lists_each_town_and_is_none_when_empty():
    logic = LogicManager()
    note = logic.alternatives_note([{"town": "JURONG WEST", "match_count": 221, "median_price": 628_000}])
    assert note == ("Other towns to consider (same flat type, size and lease, within budget): "
                    "Jurong West (221 sales, median $628,000).")
    assert logic.alternatives_note([]) is None


def test_advisor_limits_can_be_changed():
    advisor = AlternativeTownAdvisor(max_towns=1, min_sales=20)
    picked = advisor.pick([town("A", 19, 600_000), town("B", 25, 650_000), town("C", 40, 680_000)], CRITERIA)
    assert [p["town"] for p in picked] == ["C"]


if __name__ == "__main__":
    for name, function in sorted(globals().items()):
        if name.startswith("test_") and callable(function):
            function()
            print("PASS ", name)
