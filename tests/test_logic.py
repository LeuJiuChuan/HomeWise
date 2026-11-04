"""Test only logic_manager using 10 saved AI search scenarios.

Run all tests: python -m tests.test_scripts
Run only these tests: python -m tests.test_logic
All inputs and expected outcomes are hardcoded in data/ai_test_results.json.
"""
import argparse
import json
import sys
from pathlib import Path

from logic_manager import (AssessmentContext, ConfidenceCalculator,
                           CriteriaValidator, LogicManager)

parser = argparse.ArgumentParser(description="Test logic_manager with saved AI responses.")
parser.add_argument("--fixtures", type=Path,
                    default=Path(__file__).resolve().parents[1] / "data" / "ai_test_results.json")
args, _ = parser.parse_known_args()   # ignore the test runner's own arguments
with args.fixtures.open(encoding="utf-8") as fixture_file:
    AI_RESULTS = json.load(fixture_file)
CASES = AI_RESULTS["cases"]
if not 1 <= len(CASES) <= 10:
    raise ValueError("The fixture file must contain between 1 and 10 scenarios.")

LOGIC = LogicManager()


def test_to_number():
    """Convert the price in every saved AI criteria response."""
    for case in CASES:
        actual = CriteriaValidator.to_number(case["ai_criteria"].get("max_price"))
        assert actual == case["expected"]["number"], case["name"]


def test_validate_criteria():
    """Check the cleaned criteria, warnings and error for every scenario."""
    for case in CASES:
        clean, notes, error = LOGIC.validate_criteria(
            case["ai_criteria"], AI_RESULTS["vocabulary"])
        assert clean == case["expected"]["criteria"], f"{case['name']}: criteria"
        assert notes == case["expected"]["notes"], f"{case['name']}: notes"
        assert error == case["expected"]["error"], f"{case['name']}: error"


def test_active_criteria():
    """Identify the usable requirements in each saved scenario."""
    for case in CASES:
        actual = LOGIC.active_criteria(case["expected"]["criteria"])
        assert actual == case["expected"]["active_criteria"], case["name"]


def test_needs_relaxation():
    """Check whether each scenario has too few matching sales."""
    for case in CASES:
        stats = AI_RESULTS["statistics"][case["statistics"]]
        actual = LOGIC.needs_relaxation(stats["count"])
        assert actual == case["expected"]["needs_relaxation"], case["name"]


def test_compute_confidence():
    """Check confidence and its explanation using each saved AI analysis."""
    for case in CASES:
        analysis = AI_RESULTS["analyses"][case["analysis"]] if case["analysis"] else None
        expected = case["expected"]
        confidence, cause = ConfidenceCalculator().compute(
            analysis["confidence"] if analysis else None,
            len(expected["active_criteria"]), len(expected["criteria"]["unresolved"]),
            case["evidence_count"])
        assert confidence == expected["confidence"], f"{case['name']}: confidence"
        assert cause == expected["confidence_cause"], f"{case['name']}: cause"


def test_decide_label():
    """Check which business-rule outcome applies to every scenario."""
    for case in CASES:
        stats = AI_RESULTS["statistics"][case["statistics"]]
        analysis = AI_RESULTS["analyses"][case["analysis"]] if case["analysis"] else None
        context = AssessmentContext(
            stats["count"], analysis["binding_constraint"]["criterion"] if analysis else None,
            case["expected"]["confidence"], analysis is None, stats.get("median_lease_years"))
        label = LOGIC.decide_label(context)
        assert label == case["expected"]["assessment"]["label"], case["name"]


def test_assess_result():
    """Check the final assessment, including shortfalls and lease advisories."""
    for case in CASES:
        stats = AI_RESULTS["statistics"][case["statistics"]]
        analysis = AI_RESULTS["analyses"][case["analysis"]] if case["analysis"] else None
        relaxation = AI_RESULTS["relaxations"][case["relaxation"]]
        result = LOGIC.assess_result(
            case["expected"]["criteria"], stats, relaxation, analysis)
        for key, expected in case["expected"]["assessment"].items():
            assert result[key] == expected, f"{case['name']}: {key}"


def main() -> int:
    """Run each logic test across the saved scenarios and report failures."""
    tests = [(name, func) for name, func in sorted(globals().items())
             if name.startswith("test_") and callable(func)]
    failures = 0
    for name, func in tests:
        try:
            func()
            print(f"PASS  {name}")
        except Exception as error:
            failures += 1
            print(f"FAIL  {name}: {type(error).__name__}: {error}")
    print(f"\n{len(tests) - failures}/{len(tests)} tests passed ({len(CASES)} saved scenarios each)")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
