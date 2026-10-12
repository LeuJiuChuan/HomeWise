"""Tests for logic_manager.py.

Run from the project folder with:  python test_logic_manager.py
Each test checks one thing. A test passes if all its asserts are true.
"""
import logic_manager as lm


# A small, made-up vocabulary so the tests don't need the real dataset
VOCAB = {"towns": ["PUNGGOL", "SENGKANG"], "flat_types": ["4 ROOM", "5 ROOM"]}


def make_stats(count, median_lease=80):
    """Fake search statistics, shaped like the ones data_manager produces."""
    return {
        "count": count,
        "price": {"min": 400000, "median": 500000, "max": 600000},
        "price_per_sqm": {"p25": 4500, "p75": 5500},
        "median_floor_area_sqm": 93,
        "median_lease_years": median_lease,
        "common_town": "PUNGGOL",
        "common_flat_type": "4 ROOM",
        "common_flat_model": "Model A",
        "typical_storey_band": "07 TO 09",
        "representative": {"block": "123", "street": "PUNGGOL FIELD"},
    }


def make_analysis(confidence=0.9, binding="none"):
    """Fake AI analysis, shaped like the one ai_manager produces."""
    return {
        "confidence": confidence,
        "binding_constraint": {"criterion": binding, "explanation": "test explanation"},
        "profile_summary": "A typical 4-room flat.",
        "pros": ["good price"],
        "cons": ["far from city"],
        "reasoning": "test reasoning",
    }


# ---------- to_number ----------

def test_to_number():
    assert lm.to_number("5") == 5.0          # text that is a number
    assert lm.to_number(3) == 3.0            # whole number
    assert lm.to_number(None) is None        # empty
    assert lm.to_number(True) is None        # True/False is not a real number
    assert lm.to_number("banana") is None    # not a number at all


# ---------- active_criteria ----------

def test_active_criteria():
    criteria = {"towns": ["PUNGGOL"], "flat_types": [], "max_price": 500000}
    assert lm.active_criteria(criteria) == ["town", "price"]


def test_active_criteria_counts_pair_once():
    criteria = {"min_storey": 5, "max_storey": 10}
    assert lm.active_criteria(criteria) == ["storey"]   # not ["storey", "storey"]


# ---------- needs_relaxation ----------

def test_needs_relaxation():
    assert lm.needs_relaxation(0) is True
    assert lm.needs_relaxation(4) is True
    assert lm.needs_relaxation(5) is False   # 5 is enough
    assert lm.needs_relaxation(50) is False


# ---------- validate_criteria ----------

def test_validate_keeps_good_values():
    raw = {"towns": [" punggol "], "flat_types": ["4 room"], "max_price": 500000}
    clean, notes, error = lm.validate_criteria(raw, VOCAB)
    assert clean["towns"] == ["PUNGGOL"]     # spaces removed, made capital
    assert clean["flat_types"] == ["4 ROOM"]
    assert clean["max_price"] == 500000
    assert notes == []
    assert error is None


def test_validate_drops_unknown_town():
    raw = {"towns": ["Candyland"], "max_price": 500000}
    clean, notes, error = lm.validate_criteria(raw, VOCAB)
    assert clean["towns"] == []
    assert len(notes) == 1
    assert "town 'Candyland'" in clean["unresolved"]


def test_validate_drops_silly_number():
    raw = {"towns": ["PUNGGOL"], "min_storey": 900}
    clean, notes, error = lm.validate_criteria(raw, VOCAB)
    assert clean["min_storey"] is None       # floor 900 is thrown away
    assert "min_storey" in clean["unresolved"]


def test_validate_drops_mixed_up_pair():
    raw = {"towns": ["PUNGGOL"], "min_storey": 20, "max_storey": 5}
    clean, notes, error = lm.validate_criteria(raw, VOCAB)
    assert clean["min_storey"] is None       # minimum above maximum: both dropped
    assert clean["max_storey"] is None


def test_validate_error_when_nothing_left():
    raw = {"towns": ["Candyland"]}
    clean, notes, error = lm.validate_criteria(raw, VOCAB)
    assert error is not None


# ---------- compute_confidence ----------

def test_confidence_ai_failed():
    confidence, cause = lm.compute_confidence(None, 3, 0, 20)
    assert confidence == 0.0


def test_confidence_takes_lower_score():
    # clarity 3/4 = 0.75, evidence 8/10 = 0.8, computed 0.6; AI says 0.9
    confidence, cause = lm.compute_confidence(0.9, 3, 1, 8)
    assert confidence == 0.6
    assert cause == "some parts of the request could not be matched to the data"


def test_confidence_few_sales():
    # clarity 1.0, evidence 3/10 = 0.3, computed 0.3
    confidence, cause = lm.compute_confidence(0.9, 3, 0, 3)
    assert confidence == 0.3
    assert cause == "few transactions support this result"


def test_confidence_ai_less_sure():
    # computed 1.0 (clear request, 10+ sales), AI only 0.6
    confidence, cause = lm.compute_confidence(0.6, 3, 0, 15)
    assert confidence == 0.6
    assert cause == "the AI judged the result to be uncertain"


def test_confidence_evidence_capped():
    # 50 sales should count the same as 10
    confidence, cause = lm.compute_confidence(1.0, 3, 0, 50)
    assert confidence == 1.0
    assert cause == ""


# ---------- decide_label ----------

def test_label_budget():
    assert lm.decide_label(2, "price", 0.8, False) == lm.LABEL_BUDGET


def test_label_budget_beats_no_matches():
    # 0 sales but price is clearly the problem: rule 1 wins over rule 2
    assert lm.decide_label(0, "price", 0.8, False) == lm.LABEL_BUDGET


def test_label_no_matches():
    assert lm.decide_label(0, "town", 0.8, False) == lm.LABEL_NO_MATCHES


def test_label_insufficient():
    assert lm.decide_label(3, "town", 0.8, False) == lm.LABEL_INSUFFICIENT


def test_label_low_confidence():
    assert lm.decide_label(12, "none", 0.4, False) == lm.LABEL_LOW_CONFIDENCE
    assert lm.decide_label(12, None, 0.9, True) == lm.LABEL_LOW_CONFIDENCE   # AI failed


def test_label_achievable():
    assert lm.decide_label(30, "none", 0.85, False) == lm.LABEL_ACHIEVABLE


def test_label_tight():
    assert lm.decide_label(12, "none", 0.75, False) == lm.LABEL_TIGHT    # high confidence but under 20 sales


def test_label_edge_values():
    assert lm.decide_label(5, "none", 0.50, False) == lm.LABEL_TIGHT     # 0.50 exactly is NOT low
    assert lm.decide_label(20, "none", 0.70, False) == lm.LABEL_ACHIEVABLE   # 20 and 0.70 exactly count


# ---------- assess_result ----------

def test_assess_achievable():
    criteria = {"towns": ["PUNGGOL"], "flat_types": ["4 ROOM"], "unresolved": []}
    result = lm.assess_result(criteria, make_stats(30), [], make_analysis(0.9))
    assert result["label"] == lm.LABEL_ACHIEVABLE
    assert result["price_range"] is not None     # enough sales, so details are shown
    assert result["pros"] == ["good price"]
    assert result["flags"] == []                 # lease of 80 is fine


def test_assess_lease_flag():
    criteria = {"towns": ["PUNGGOL"], "unresolved": []}
    result = lm.assess_result(criteria, make_stats(30, median_lease=55), [], make_analysis(0.9))
    assert lm.FLAG_LEASE in result["flags"]


def test_assess_ai_failed():
    criteria = {"towns": ["PUNGGOL"], "unresolved": []}
    result = lm.assess_result(criteria, make_stats(30), [], None)
    assert result["label"] == lm.LABEL_LOW_CONFIDENCE
    assert result["pros"] == []                  # AI opinions hidden
    assert result["reasoning"] == ""
    assert len(result["caveats"]) == 1


def test_assess_budget_shortfall():
    criteria = {"towns": ["PUNGGOL"], "max_price": 500000, "unresolved": []}
    relaxation = [{"criterion": "price", "matches_if_relaxed": 40, "median_price": 650000}]
    result = lm.assess_result(criteria, make_stats(2), relaxation, make_analysis(0.9, "price"))
    assert result["label"] == lm.LABEL_BUDGET
    assert result["shortfall"] == 150000         # 650,000 - 500,000
    assert result["price_range"] is None         # only 2 sales, so details hidden
    assert result["binding_constraint"]["matches_if_relaxed"] == 40


# ---------- run all the tests ----------

if __name__ == "__main__":
    tests = [value for name, value in list(globals().items()) if name.startswith("test_")]
    passed = 0
    for test in tests:
        try:
            test()
            print("PASS", test.__name__)
            passed += 1
        except AssertionError:
            print("FAIL", test.__name__)
    print(f"\n{passed} of {len(tests)} tests passed")