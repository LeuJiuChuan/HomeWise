"""Part 2 tests for the business-rule classes (no fixture file or API needed).

Run all tests: python -m tests.test_scripts
Run only these tests: python -m tests.test_rules
"""

from logic_manager import (AssessmentContext, BudgetUnrealisticRule, LabelRule,
                           LeaseAdvisoryRule, LogicManager)


def context(count, binding=None, confidence=0.8, ai_failed=False, lease=70):
    return AssessmentContext(count, binding, confidence, ai_failed, lease)


def test_budget_rule_needs_all_three_conditions():
    rule = BudgetUnrealisticRule()
    assert rule.applies(context(2, "price", 0.8))
    assert not rule.applies(context(2, "town", 0.8)), "binding must be price"
    assert not rule.applies(context(2, "price", 0.5)), "confidence must be 0.70+"
    assert not rule.applies(context(5, "price", 0.8)), "must have under 5 matches"


def test_default_rules_give_each_label():
    logic = LogicManager()
    assert logic.decide_label(context(2, "price", 0.9)) == "Budget unrealistic"
    assert logic.decide_label(context(0, None, 0.0, True)) == "No matches"
    assert logic.decide_label(context(3)) == "Insufficient data"
    assert logic.decide_label(context(30, ai_failed=True)) == "Low confidence"
    assert logic.decide_label(context(30, confidence=0.4)) == "Low confidence"
    assert logic.decide_label(context(30, confidence=0.8)) == "Achievable"
    assert logic.decide_label(context(10, confidence=0.6)) == "Tight but viable"


def test_lease_flag_only_with_matches_under_60_years():
    rule = LeaseAdvisoryRule()
    assert rule.applies(context(10, lease=55))
    assert not rule.applies(context(10, lease=65))
    assert not rule.applies(context(0, lease=None))


def test_new_rule_can_be_added_without_editing_logic_manager():
    """OCP: inject an extra rule; LogicManager's code is unchanged."""

    class HugeSampleRule(LabelRule):
        @property
        def label(self):
            return "Very well supported"

        def applies(self, ctx):
            return ctx.match_count >= 100

    logic = LogicManager(label_rules=[HugeSampleRule()] + LogicManager.default_label_rules())
    assert logic.decide_label(context(150)) == "Very well supported"
    assert logic.decide_label(context(30)) == "Achievable"
