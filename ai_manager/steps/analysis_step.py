"""AnalysisStep: steps 3-4, statistics -> binding constraint and explanation."""
import json
from typing import Optional

from .ai_step import AIStep
from ..constants import BINDING_CHOICES
from ..helpers.json_reply import JsonReply


class AnalysisStep(AIStep):
    """Steps 3 and 4: identify the binding requirement and explain the results."""

    @property
    def name(self) -> str:
        return "analysis"

    def build_prompt(self, criteria: dict, stats: dict, relaxation: list[dict],
                     comparables: Optional[list[dict]] = None) -> str:
        comparables_line = (
            f"Most recent matching sales (newest first): {json.dumps(comparables, sort_keys=True)}\n"
            if comparables else ""
        )
        comparables_rule = (
            "- Use one pro or con to say whether the recent sales sit above or below the median, "
            "quoting one sale's month and price.\n"
            if comparables else ""
        )
        return (
            "A buyer's HDB resale search was run over completed transactions from the last 12 months. "
            "All figures below were computed by the program. Use ONLY these figures.\n"
            f"Criteria: {json.dumps(criteria, sort_keys=True)}\n"
            f"Search statistics: {json.dumps(stats, sort_keys=True)}\n"
            f"If each criterion alone were dropped (empty list means not needed): "
            f"{json.dumps(relaxation, sort_keys=True)}\n"
            f"{comparables_line}"
            "Return ONLY a JSON object with exactly these keys:\n"
            '{"binding_constraint": {"criterion": str, "explanation": str}, "profile_summary": str, '
            '"pros": [{"point": str, "figure": str}], "cons": [{"point": str, "figure": str}], '
            '"confidence": number, "reasoning": str}\n'
            f"Rules:\n- binding_constraint.criterion is one of {json.dumps(BINDING_CHOICES)}: the requirement that "
            "most limits the results, or 'none' if there are plenty of matches. Weigh which requirements the buyer "
            "marked firm. If the search has few or no matches, use the relaxation figures to say what relaxing it yields.\n"
            "- Every pro and con needs a 'figure' that quotes a value from the data above.\n"
            f"{comparables_rule}"
            "- confidence is 0 to 1: how far this result can be relied upon.\n"
            "- reasoning is one short paragraph. This is not a purchase recommendation."
        )

    @staticmethod
    def _valid_points(points) -> bool:
        """True if `points` is a list of {'point': str, 'figure': str}."""
        return isinstance(points, list) and all(
            isinstance(item, dict) and isinstance(item.get("point"), str) and isinstance(item.get("figure"), str)
            for item in points
        )

    def validate(self, data) -> tuple[bool, str]:
        if not isinstance(data, dict):
            return False, "response is not a JSON object"
        binding = data.get("binding_constraint")
        if not isinstance(binding, dict) or binding.get("criterion") not in BINDING_CHOICES:
            return False, "'binding_constraint.criterion' is missing or not an allowed value"
        if not isinstance(binding.get("explanation"), str):
            return False, "'binding_constraint.explanation' must be a string"
        for key in ("profile_summary", "reasoning"):
            if not isinstance(data.get(key), str):
                return False, f"'{key}' must be a string"
        for key in ("pros", "cons"):
            if not self._valid_points(data.get(key)):
                return False, f"'{key}' must be a list of point/figure objects"
        confidence = data.get("confidence")
        if not JsonReply.is_number(confidence) or not 0 <= confidence <= 1:
            return False, "'confidence' must be a number from 0 to 1"
        return True, ""
