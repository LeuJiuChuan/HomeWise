"""Rules that set the outcome label. Checked in order; the first that applies wins."""

from .budget_unrealistic_rule import BudgetUnrealisticRule
from .no_matches_rule import NoMatchesRule
from .insufficient_data_rule import InsufficientDataRule
from .low_confidence_rule import LowConfidenceRule
from .achievable_rule import AchievableRule
from .tight_but_viable_rule import TightButViableRule

__all__ = ["BudgetUnrealisticRule", "NoMatchesRule", "InsufficientDataRule",
           "LowConfidenceRule", "AchievableRule", "TightButViableRule"]
