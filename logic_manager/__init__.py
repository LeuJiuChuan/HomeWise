"""Logic Manager: validates AI-parsed criteria and applies the business rules.

Layer 3 of the pipeline. No printing, no files, no API calls.
Label rules are checked in order; the first match sets the label. Flag rules all run.

Part 2 (OOP) version. Folder layout (one class per file):

    logic_manager/
        settings.py                          thresholds used everywhere
        validation/
            criteria_validator.py            CriteriaValidator
        confidence/
            confidence_calculator.py         ConfidenceCalculator
        alternatives/
            alternative_town_advisor.py      AlternativeTownAdvisor (other towns to suggest)
        rules/
            context/
                assessment_context.py        AssessmentContext
            base/
                rule.py                      Rule (ABC)
                label_rule.py                LabelRule (ABC)
                flag_rule.py                 FlagRule (ABC)
            label_rules/
                budget_unrealistic_rule.py   BudgetUnrealisticRule   (rule 1)
                no_matches_rule.py           NoMatchesRule           (rule 2)
                insufficient_data_rule.py    InsufficientDataRule    (rule 3)
                low_confidence_rule.py       LowConfidenceRule       (rule 5)
                achievable_rule.py           AchievableRule          (rule 6)
                tight_but_viable_rule.py     TightButViableRule      (rule 7)
            flag_rules/
                lease_advisory_rule.py       LeaseAdvisoryRule       (rule 4)
        manager/
            logic_manager.py                 LogicManager (what main.py / app.py call)

Everything is re-exported here, so `from logic_manager import LogicManager` still works.
"""

from .settings import (EVIDENCE_FULL_COUNT, HIGH_CONFIDENCE, LEASE_ADVISORY_YEARS,
                       LOW_CONFIDENCE, MAX_ALTERNATIVE_TOWNS, THIN_EVIDENCE_COUNT,
                       WELL_SUPPORTED_COUNT)
from .validation import CriteriaValidator
from .confidence import ConfidenceCalculator
from .alternatives import AlternativeTownAdvisor
from .rules import (AchievableRule, AssessmentContext, BudgetUnrealisticRule, FlagRule,
                    InsufficientDataRule, LabelRule, LeaseAdvisoryRule, LowConfidenceRule,
                    NoMatchesRule, Rule, TightButViableRule)
from .manager import LogicManager

__all__ = [
    "THIN_EVIDENCE_COUNT", "WELL_SUPPORTED_COUNT", "EVIDENCE_FULL_COUNT",
    "HIGH_CONFIDENCE", "LOW_CONFIDENCE", "LEASE_ADVISORY_YEARS", "MAX_ALTERNATIVE_TOWNS",
    "CriteriaValidator", "ConfidenceCalculator", "AlternativeTownAdvisor", "AssessmentContext",
    "Rule", "LabelRule", "FlagRule",
    "BudgetUnrealisticRule", "NoMatchesRule", "InsufficientDataRule",
    "LowConfidenceRule", "AchievableRule", "TightButViableRule", "LeaseAdvisoryRule",
    "LogicManager",
]
