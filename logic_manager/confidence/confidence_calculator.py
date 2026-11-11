"""ConfidenceCalculator: blends AI confidence with a data-based measure."""

from typing import Optional

from ..settings import EVIDENCE_FULL_COUNT


class ConfidenceCalculator:
    """Blend the AI's self-reported confidence with a measure computed from the data.

    The computed measure is (share of request resolved cleanly) x (evidence volume).
    The lower of the two governs.
    """

    # ------------------------------------------------------- entry point ---

    def compute(self, ai_confidence: Optional[float], active_count: int,
                unresolved_count: int, evidence_count: int) -> tuple[float, str]:
        """Returns (confidence, cause of any limitation)."""
        if ai_confidence is None:
            return 0.0, "the AI analysis was unavailable"
        clarity = self._clarity(active_count, unresolved_count)
        evidence = self._evidence(evidence_count)
        computed = round(clarity * evidence, 2)
        claimed = round(min(1.0, max(0.0, ai_confidence)), 2)
        final = min(claimed, computed)
        return final, self._explain(final, computed, clarity, evidence)

    # ----------------------------------------------------------- helpers ---

    @staticmethod
    def _clarity(active_count: int, unresolved_count: int) -> float:
        """Share of the request that was matched to the data (0.0 to 1.0)."""
        total = active_count + unresolved_count
        return active_count / total if total else 0.0

    @staticmethod
    def _evidence(evidence_count: int) -> float:
        """How many sales back the result, scaled to 0.0 to 1.0."""
        return min(1.0, evidence_count / EVIDENCE_FULL_COUNT)

    @staticmethod
    def _explain(final: float, computed: float, clarity: float, evidence: float) -> str:
        """Plain-English reason the confidence is below 1.0 (empty if it isn't)."""
        if final == computed and computed < 1.0:
            if clarity < evidence:
                return "some parts of the request could not be matched to the data"
            return "few transactions support this result"
        if final < 1.0:
            return "the AI judged the result to be uncertain"
        return ""
