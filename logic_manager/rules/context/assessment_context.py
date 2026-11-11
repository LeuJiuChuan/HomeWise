"""AssessmentContext: the facts every rule looks at (one object, not 5 arguments)."""

from typing import Optional


class AssessmentContext:
    """The facts the rules decide on. Read-only after creation."""

    def __init__(self, match_count: int, binding: Optional[str], confidence: float,
                 ai_failed: bool, median_lease_years: Optional[float]):
        self._match_count = match_count
        self._binding = binding
        self._confidence = confidence
        self._ai_failed = ai_failed
        self._median_lease_years = median_lease_years

    @property
    def match_count(self) -> int:
        return self._match_count

    @property
    def binding(self) -> Optional[str]:
        return self._binding

    @property
    def confidence(self) -> float:
        return self._confidence

    @property
    def ai_failed(self) -> bool:
        return self._ai_failed

    @property
    def median_lease_years(self) -> Optional[float]:
        return self._median_lease_years
