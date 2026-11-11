"""Rule 4: Lease advisory."""

from ...settings import LEASE_ADVISORY_YEARS
from ..base import FlagRule
from ..context import AssessmentContext


class LeaseAdvisoryRule(FlagRule):
    """Rule 4 (independent flag): median remaining lease under 60 years."""

    @property
    def message(self) -> str:
        return "Lease advisory: median remaining lease of matching flats is under 60 years."

    def applies(self, context: AssessmentContext) -> bool:
        return context.match_count > 0 and context.median_lease_years < LEASE_ADVISORY_YEARS
