"""Logic Manager: validates AI-parsed criteria and applies the business rules.

Layer 3 of the pipeline. No printing, no files, no API calls.
Label rules are checked in order; the first match sets the label. Flag rules all run.

Part 2 (OOP) version. Classes:
    CriteriaValidator      - checks AI-parsed criteria against the data and sane bounds
    ConfidenceCalculator   - blends AI confidence with a data-based measure
    AssessmentContext      - the facts every rule looks at (one object, not 5 arguments)
    Rule (ABC)             - something that applies or not to a context
        LabelRule (ABC)    - a rule that, if it applies, names the outcome label
            BudgetUnrealisticRule, NoMatchesRule, InsufficientDataRule,
            LowConfidenceRule, AchievableRule, TightButViableRule
        FlagRule (ABC)     - a rule that, if it applies, adds a warning
            LeaseAdvisoryRule
    LogicManager           - what main.py calls; holds the rules it is given
"""

from abc import ABC, abstractmethod
from typing import Optional


THIN_EVIDENCE_COUNT = 5          # below 5 matching flats the result is "thin evidence", too few to be sure
WELL_SUPPORTED_COUNT = 20        # 20 and above is "well supported"
EVIDENCE_FULL_COUNT = 10         # evidence score is matching sales / 10, capped at 1.0 (10+ sales = full marks)
HIGH_CONFIDENCE = 0.70           # to reach 0.70 (high), you need at least 7 sales (7 / 10 = 0.7)
LOW_CONFIDENCE = 0.50            # to reach 0.50 (not low), you need at least 5 sales (5 / 10 = 0.5)
LEASE_ADVISORY_YEARS = 60        # warning if matching flats have under 60 years left on the lease


# ------------------------------------------------------------ validation ---

class CriteriaValidator:
    """Checks the AI's raw criteria against the dataset vocabulary and numeric limits."""

    CRITERION_FIELDS = {
        "town": ["towns"],
        "flat_type": ["flat_types"],
        "storey": ["min_storey", "max_storey"],
        "floor_area": ["min_area", "max_area"],
        "lease": ["min_lease_years"],
        "price": ["min_price", "max_price"],
    }
    BOUND_LIMITS = {
        "min_storey": (1, 50), "max_storey": (1, 50),
        "min_area": (10, 400), "max_area": (10, 400),
        "min_lease_years": (1, 99),
        "min_price": (10_000, 10_000_000), "max_price": (10_000, 10_000_000),
    }
    BOUND_PAIRS = [("min_storey", "max_storey"), ("min_area", "max_area"), ("min_price", "max_price")]

    @staticmethod
    def to_number(value) -> Optional[float]:
        """Convert a value to a number, or None if it is missing or not numeric."""
        if value is None or isinstance(value, bool):
            return None
        try:
            return float(value)
        except (TypeError, ValueError):
            return None

    @classmethod
    def active_criteria(cls, criteria: dict) -> list[str]:
        """Names of the criteria the buyer actually specified, in a fixed order."""
        names = []
        for name, fields in cls.CRITERION_FIELDS.items():
            for field in fields:
                if criteria.get(field) not in (None, []):
                    names.append(name)
                    break
        return names

    def validate(self, criteria: dict, vocabulary: dict) -> tuple[dict, list[str], Optional[str]]:
        """Returns (clean_criteria, notes, error). Invalid values are dropped and recorded in
        'unresolved'; `error` is set only when no usable criterion remains."""
        notes = []
        unresolved = [str(item) for item in criteria.get("unresolved", [])]
        clean = {"towns": [], "flat_types": [], "unresolved": unresolved}

        for key, label in (("towns", "town"), ("flat_types", "flat type")):
            for value in criteria.get(key, []):
                name = str(value).strip().upper()
                if name in vocabulary[key]:
                    if name not in clean[key]:
                        clean[key].append(name)
                else:
                    notes.append(f"Ignored unknown {label} '{value}'.")
                    unresolved.append(f"{label} '{value}'")

        for field, (low, high) in self.BOUND_LIMITS.items():
            value = self.to_number(criteria.get(field))
            if value is not None and not low <= value <= high:
                notes.append(f"Ignored {field.replace('_', ' ')} {value:g}: outside {low:g} to {high:g}.")
                unresolved.append(field)
                value = None
            clean[field] = value

        for low_key, high_key in self.BOUND_PAIRS:
            if clean[low_key] is not None and clean[high_key] is not None and clean[low_key] > clean[high_key]:
                notes.append(f"Ignored {low_key} and {high_key}: minimum is above maximum.")
                unresolved.append(f"{low_key}/{high_key}")
                clean[low_key] = None
                clean[high_key] = None

        names = self.active_criteria(clean)
        clean["firm"] = [name for name in criteria.get("firm", []) if name in names]
        if not names:
            return clean, notes, "No usable search criteria were found in the request."
        return clean, notes, None


# ------------------------------------------------------------ confidence ---

class ConfidenceCalculator:
    """Blend the AI's self-reported confidence with a measure computed from the data.

    The computed measure is (share of request resolved cleanly) x (evidence volume).
    The lower of the two governs.
    """

    def compute(self, ai_confidence: Optional[float], active_count: int,
                unresolved_count: int, evidence_count: int) -> tuple[float, str]:
        """Returns (confidence, cause of any limitation)."""
        if ai_confidence is None:
            return 0.0, "the AI analysis was unavailable"
        total = active_count + unresolved_count
        clarity = active_count / total if total else 0.0
        evidence = min(1.0, evidence_count / EVIDENCE_FULL_COUNT)
        computed = round(clarity * evidence, 2)
        claimed = round(min(1.0, max(0.0, ai_confidence)), 2)
        final = min(claimed, computed)
        if final == computed and computed < 1.0:
            if clarity < evidence:
                return final, "some parts of the request could not be matched to the data"
            return final, "few transactions support this result"
        if final < 1.0:
            return final, "the AI judged the result to be uncertain"
        return final, ""


# ----------------------------------------------------------------- rules ---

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


class Rule(ABC):
    """A business rule: does it apply to this search?"""

    @abstractmethod
    def applies(self, context: AssessmentContext) -> bool:
        """True when the rule's condition holds."""


class LabelRule(Rule):
    """A rule that sets the outcome label when it applies."""

    @property
    @abstractmethod
    def label(self) -> str:
        """The label shown to the buyer."""


class FlagRule(Rule):
    """A rule that adds a warning when it applies, alongside any label."""

    @property
    @abstractmethod
    def message(self) -> str:
        """The warning shown to the buyer."""


class BudgetUnrealisticRule(LabelRule):
    """Rule 1 (multi-condition): few matches AND price is the binding constraint AND high confidence."""

    @property
    def label(self) -> str:
        return "Budget unrealistic"

    def applies(self, context: AssessmentContext) -> bool:
        return (context.match_count < THIN_EVIDENCE_COUNT
                and context.binding == "price"
                and context.confidence >= HIGH_CONFIDENCE)


class NoMatchesRule(LabelRule):
    """Rule 2: zero matching sales."""

    @property
    def label(self) -> str:
        return "No matches"

    def applies(self, context: AssessmentContext) -> bool:
        return context.match_count == 0


class InsufficientDataRule(LabelRule):
    """Rule 3: 1 to 4 matching sales, too few to judge."""

    @property
    def label(self) -> str:
        return "Insufficient data"

    def applies(self, context: AssessmentContext) -> bool:
        return context.match_count < THIN_EVIDENCE_COUNT


class LowConfidenceRule(LabelRule):
    """Rule 5: the AI failed or confidence is below 0.50."""

    @property
    def label(self) -> str:
        return "Low confidence"

    def applies(self, context: AssessmentContext) -> bool:
        return context.ai_failed or context.confidence < LOW_CONFIDENCE


class AchievableRule(LabelRule):
    """Rule 6: 20+ matching sales and confidence 0.70 or above."""

    @property
    def label(self) -> str:
        return "Achievable"

    def applies(self, context: AssessmentContext) -> bool:
        return context.match_count >= WELL_SUPPORTED_COUNT and context.confidence >= HIGH_CONFIDENCE


class TightButViableRule(LabelRule):
    """Rule 7: everything else. Always applies, so keep it last."""

    @property
    def label(self) -> str:
        return "Tight but viable"

    def applies(self, context: AssessmentContext) -> bool:
        return True


class LeaseAdvisoryRule(FlagRule):
    """Rule 4 (independent flag): median remaining lease under 60 years."""

    @property
    def message(self) -> str:
        return "Lease advisory: median remaining lease of matching flats is under 60 years."

    def applies(self, context: AssessmentContext) -> bool:
        return context.match_count > 0 and context.median_lease_years < LEASE_ADVISORY_YEARS


# --------------------------------------------------------------- manager ---

class LogicManager:
    """What main.py calls. Holds a list of rules (aggregation: they are passed in and
    could be shared); owns its validator and confidence calculator (composition)."""

    LABEL_BUDGET = "Budget unrealistic"
    LABEL_LOW_CONFIDENCE = "Low confidence"

    def __init__(self, label_rules: Optional[list[LabelRule]] = None,
                 flag_rules: Optional[list[FlagRule]] = None):
        self._label_rules = label_rules if label_rules is not None else self.default_label_rules()
        self._flag_rules = flag_rules if flag_rules is not None else [LeaseAdvisoryRule()]
        self._validator = CriteriaValidator()
        self._confidence = ConfidenceCalculator()

    @staticmethod
    def default_label_rules() -> list[LabelRule]:
        """Rules 1, 2, 3, 5, 6, 7 in order; the first that applies wins."""
        return [BudgetUnrealisticRule(), NoMatchesRule(), InsufficientDataRule(),
                LowConfidenceRule(), AchievableRule(), TightButViableRule()]

    def active_criteria(self, criteria: dict) -> list[str]:
        return self._validator.active_criteria(criteria)

    def needs_relaxation(self, match_count: int) -> bool:
        """True when the result is empty or thin, so the binding constraint must be found."""
        return match_count < THIN_EVIDENCE_COUNT

    def validate_criteria(self, criteria: dict, vocabulary: dict) -> tuple[dict, list[str], Optional[str]]:
        return self._validator.validate(criteria, vocabulary)

    def decide_label(self, context: AssessmentContext) -> str:
        """Polymorphism: each rule decides for itself; this loop never changes."""
        for rule in self._label_rules:
            if rule.applies(context):
                return rule.label
        return TightButViableRule().label     # safety net if a custom list has no catch-all

    def assess_result(self, criteria: dict, stats: dict, relaxation: list[dict],
                      analysis: Optional[dict]) -> dict:
        """Combine search statistics, relaxation counts and the AI analysis into a final result."""
        count = stats.get("count", 0)
        ai_failed = analysis is None
        binding = analysis["binding_constraint"]["criterion"] if analysis else None
        relaxed = next((item for item in relaxation if item["criterion"] == binding), None)
        # 5 or more sales -> use the real count; fewer -> use the count after loosening the problem wish
        evidence = count if count >= THIN_EVIDENCE_COUNT else (relaxed["matches_if_relaxed"] if relaxed else 0)

        confidence, cause = self._confidence.compute(
            analysis["confidence"] if analysis else None,
            len(self.active_criteria(criteria)), len(criteria.get("unresolved", [])), evidence,
        )
        context = AssessmentContext(count, binding, confidence, ai_failed,
                                    stats.get("median_lease_years"))
        label = self.decide_label(context)
        flags = [rule.message for rule in self._flag_rules if rule.applies(context)]

        caveats = []
        if ai_failed:
            caveats.append("The AI analysis could not be completed, so no assessment is given.")
        if confidence < LOW_CONFIDENCE and cause and not ai_failed:
            caveats.append(f"Low confidence because {cause}.")

        # Only for "Budget unrealistic": typical price without the budget limit, minus the budget
        shortfall = None
        if label == self.LABEL_BUDGET and relaxed and relaxed["median_price"] is not None:
            gap = relaxed["median_price"] - (criteria.get("max_price") or 0)
            shortfall = gap if gap > 0 else None

        enough = count >= THIN_EVIDENCE_COUNT
        replace_assessment = label == self.LABEL_LOW_CONFIDENCE      # rule 5 replaces the assessment
        price_range = None
        profile = None
        if enough:                                                   # rule 3: suppress thin evidence
            price_range = {**stats["price"],
                           "per_sqm_p25": stats["price_per_sqm"]["p25"],
                           "per_sqm_p75": stats["price_per_sqm"]["p75"]}
            profile = {
                "summary": analysis["profile_summary"] if analysis else "",
                "median_floor_area_sqm": stats["median_floor_area_sqm"],
                "median_lease_years": stats["median_lease_years"],
                "common_town": stats["common_town"],
                "common_flat_type": stats["common_flat_type"],
                "common_flat_model": stats["common_flat_model"],
                "typical_storey_band": stats["typical_storey_band"],
                "representative": stats["representative"],
            }

        binding_constraint = None
        if analysis and binding != "none":
            binding_constraint = {
                "criterion": binding,
                "explanation": analysis["binding_constraint"]["explanation"],
                "matches_if_relaxed": relaxed["matches_if_relaxed"] if relaxed else None,
            }

        hide_ai = ai_failed or replace_assessment
        return {
         
            "label": label,
            "flags": flags,
            "caveats": caveats,
            "confidence": confidence,
            "confidence_cause": cause,
            "match_count": count,
            "price_range": price_range,
            "profile": profile,
            "binding_constraint": binding_constraint,
            "relaxation_triggered": self.needs_relaxation(count),
            "relaxation": relaxation,
            "shortfall": shortfall,
            "pros": [] if hide_ai else analysis["pros"],
            "cons": [] if hide_ai else analysis["cons"],
            "recommendations": [] if hide_ai else analysis.get("recommendations", []),
            "reasoning": "" if hide_ai else analysis["reasoning"],
        
        }
