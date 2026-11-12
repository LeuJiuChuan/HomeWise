"""LogicManager: what main.py calls; holds the rules it is given."""

from typing import Optional

from ..alternatives import AlternativeTownAdvisor
from ..confidence import ConfidenceCalculator
from ..rules import (AchievableRule, AssessmentContext, BudgetUnrealisticRule, FlagRule,
                     InsufficientDataRule, LabelRule, LeaseAdvisoryRule, LowConfidenceRule,
                     NoMatchesRule, TightButViableRule)
from ..settings import LOW_CONFIDENCE, THIN_EVIDENCE_COUNT
from ..validation import CriteriaValidator


class LogicManager:
    """What main.py calls. Holds a list of rules (aggregation: they are passed in and
    could be shared); owns its validator and confidence calculator (composition)."""

    LABEL_BUDGET = "Budget unrealistic"
    LABEL_LOW_CONFIDENCE = "Low confidence"

    # ------------------------------------------------------------- setup ---

    def __init__(self, label_rules: Optional[list[LabelRule]] = None,
                 flag_rules: Optional[list[FlagRule]] = None):
        self._label_rules = label_rules if label_rules is not None else self.default_label_rules()
        self._flag_rules = flag_rules if flag_rules is not None else [LeaseAdvisoryRule()]
        self._validator = CriteriaValidator()
        self._confidence = ConfidenceCalculator()
        self._alternatives = AlternativeTownAdvisor()

    @staticmethod
    def default_label_rules() -> list[LabelRule]:
        """Rules 1, 2, 3, 5, 6, 7 in order; the first that applies wins."""
        return [BudgetUnrealisticRule(), NoMatchesRule(), InsufficientDataRule(),
                LowConfidenceRule(), AchievableRule(), TightButViableRule()]

    # ------------------------------------------------------------ search ---

    def active_criteria(self, criteria: dict) -> list[str]:
        return self._validator.active_criteria(criteria)

    def validate_criteria(self, criteria: dict, vocabulary: dict) -> tuple[dict, list[str], Optional[str]]:
        return self._validator.validate(criteria, vocabulary)

    def needs_relaxation(self, match_count: int) -> bool:
        """True when the result is empty or thin, so the binding constraint must be found."""
        return match_count < THIN_EVIDENCE_COUNT

    # ------------------------------------------------------ alternatives ---

    def needs_alternatives(self, label: str) -> bool:
        """True for "Budget unrealistic" and "No matches": suggest other towns."""
        return self._alternatives.needs_alternatives(label)

    def alternative_searches(self, criteria: dict, all_towns) -> dict[str, dict]:
        """{town: criteria} to search in every other town (same flat type, size, lease, budget)."""
        return self._alternatives.searches(criteria, all_towns)

    def pick_alternatives(self, candidates: list[dict], criteria: dict) -> list[dict]:
        """From [{"town", "count", "median_price"}], the few towns with enough sales within budget."""
        return self._alternatives.pick(candidates, criteria)

    def alternatives_note(self, alternatives: list[dict]) -> Optional[str]:
        """One line for the buyer listing the suggested towns, or None if there are none."""
        return self._alternatives.note(alternatives)

    # ---------------------------------------------------------- decision ---

    def decide_label(self, context: AssessmentContext) -> str:
        """Polymorphism: each rule decides for itself; this loop never changes."""
        for rule in self._label_rules:
            if rule.applies(context):
                return rule.label
        return TightButViableRule().label     # safety net if a custom list has no catch-all

    def _decide_flags(self, context: AssessmentContext) -> list[str]:
        """Every flag rule runs; each one that applies adds its warning."""
        return [rule.message for rule in self._flag_rules if rule.applies(context)]

    # -------------------------------------------------------- assessment ---

    def assess_result(self, criteria: dict, stats: dict, relaxation: list[dict],
                      analysis: Optional[dict]) -> dict:
        """Combine search statistics, relaxation counts and the AI analysis into a final result."""
        count = stats.get("count", 0)
        ai_failed = analysis is None
        binding = analysis["binding_constraint"]["criterion"] if analysis else None
        relaxed = self._find_relaxed(relaxation, binding)

        confidence, cause = self._confidence.compute(
            analysis["confidence"] if analysis else None,
            len(self.active_criteria(criteria)), len(criteria.get("unresolved", [])),
            self._evidence_count(count, relaxed),
        )
        context = AssessmentContext(count, binding, confidence, ai_failed,
                                    stats.get("median_lease_years"))
        label = self.decide_label(context)

        enough = count >= THIN_EVIDENCE_COUNT                        # rule 3: suppress thin evidence
        hide_ai = ai_failed or label == self.LABEL_LOW_CONFIDENCE    # rule 5 replaces the assessment
        pros, cons, recommendations, reasoning = self._ai_text(analysis, hide_ai)

        return {
            "label": label,
            "flags": self._decide_flags(context),
            "caveats": self._build_caveats(ai_failed, confidence, cause),
            "confidence": confidence,
            "confidence_cause": cause,
            "match_count": count,
            "price_range": self._price_range(stats) if enough else None,
            "profile": self._profile(stats, analysis) if enough else None,
            "binding_constraint": self._binding_constraint(analysis, binding, relaxed),
            "relaxation_triggered": self.needs_relaxation(count),
            "relaxation": relaxation,
            "shortfall": self._shortfall(label, relaxed, criteria),
            "pros": pros,
            "cons": cons,
            "recommendations": recommendations,
            "reasoning": reasoning,
        }

    # ------------------------------------------------ assessment helpers ---

    @staticmethod
    def _find_relaxed(relaxation: list[dict], binding: Optional[str]) -> Optional[dict]:
        """The relaxation entry for the binding criterion, if there is one."""
        return next((item for item in relaxation if item["criterion"] == binding), None)

    @staticmethod
    def _evidence_count(count: int, relaxed: Optional[dict]) -> int:
        """5 or more sales -> use the real count; fewer -> use the count after loosening the problem wish."""
        if count >= THIN_EVIDENCE_COUNT:
            return count
        return relaxed["matches_if_relaxed"] if relaxed else 0

    @staticmethod
    def _build_caveats(ai_failed: bool, confidence: float, cause: str) -> list[str]:
        """Notes telling the buyer why the result may be weak."""
        caveats = []
        if ai_failed:
            caveats.append("The AI analysis could not be completed, so no assessment is given.")
        if confidence < LOW_CONFIDENCE and cause and not ai_failed:
            caveats.append(f"Low confidence because {cause}.")
        return caveats

    def _shortfall(self, label: str, relaxed: Optional[dict], criteria: dict) -> Optional[float]:
        """Only for "Budget unrealistic": typical price without the budget limit, minus the budget."""
        if label != self.LABEL_BUDGET or not relaxed or relaxed["median_price"] is None:
            return None
        gap = relaxed["median_price"] - (criteria.get("max_price") or 0)
        return gap if gap > 0 else None

    @staticmethod
    def _price_range(stats: dict) -> dict:
        """Price quartiles plus price-per-sqm quartiles."""
        return {**stats["price"],
                "per_sqm_p25": stats["price_per_sqm"]["p25"],
                "per_sqm_p75": stats["price_per_sqm"]["p75"]}

    @staticmethod
    def _profile(stats: dict, analysis: Optional[dict]) -> dict:
        """What a typical matching flat looks like."""
        return {
            "summary": analysis["profile_summary"] if analysis else "",
            "median_floor_area_sqm": stats["median_floor_area_sqm"],
            "median_lease_years": stats["median_lease_years"],
            "common_town": stats["common_town"],
            "common_flat_type": stats["common_flat_type"],
            "common_flat_model": stats["common_flat_model"],
            "typical_storey_band": stats["typical_storey_band"],
            "representative": stats["representative"],
        }

    @staticmethod
    def _binding_constraint(analysis: Optional[dict], binding: Optional[str],
                            relaxed: Optional[dict]) -> Optional[dict]:
        """The wish that is holding the search back, and how many matches loosening it would give."""
        if not analysis or binding == "none":
            return None
        return {
            "criterion": binding,
            "explanation": analysis["binding_constraint"]["explanation"],
            "matches_if_relaxed": relaxed["matches_if_relaxed"] if relaxed else None,
        }

    @staticmethod
    def _ai_text(analysis: Optional[dict], hide_ai: bool) -> tuple[list, list, list, str]:
        """(pros, cons, recommendations, reasoning) from the AI, or empty when the assessment is hidden.
        Recommendations are optional in the AI reply, so a missing key gives an empty list."""
        if hide_ai:
            return [], [], [], ""
        return (analysis["pros"], analysis["cons"],
                analysis.get("recommendations", []), analysis["reasoning"])
