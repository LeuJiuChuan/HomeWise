"""Rule 7: Tight but viable (the catch-all)."""

from ..base import LabelRule
from ..context import AssessmentContext


class TightButViableRule(LabelRule):
    """Rule 7: everything else. Always applies, so keep it last."""

    @property
    def label(self) -> str:
        return "Tight but viable"

    def applies(self, context: AssessmentContext) -> bool:
        return True
