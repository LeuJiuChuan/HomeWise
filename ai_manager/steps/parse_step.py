"""ParseStep: step 1, prose -> raw criteria."""
import json

from .ai_step import AIStep
from ..constants import CRITERION_NAMES
from ..helpers.json_reply import JsonReply


class ParseStep(AIStep):
    """Step 1: turn the buyer's prose into raw search criteria."""

    _LIST_KEYS = ["towns", "flat_types", "firm", "unresolved"]
    _NUMBER_KEYS = ["min_storey", "max_storey", "min_area", "max_area",
                    "min_lease_years", "min_price", "max_price"]

    @property
    def name(self) -> str:
        return "parse"

    def build_prompt(self, query: str, vocabulary: dict) -> str:
        return (
            "Convert the buyer's HDB resale request into search criteria.\n"
            "Return ONLY a JSON object with exactly these keys:\n"
            '{"towns": [str], "flat_types": [str], "min_storey": number|null, "max_storey": number|null, '
            '"min_area": number|null, "max_area": number|null, "min_lease_years": number|null, '
            '"min_price": number|null, "max_price": number|null, "firm": [str], "unresolved": [str]}\n'
            "Rules:\n"
            f"- towns must come only from this list: {json.dumps(vocabulary['towns'])}\n"
            f"- flat_types must come only from this list: {json.dumps(vocabulary['flat_types'])}. "
            "'At least N rooms' means every listed type with N or more rooms; "
            "EXECUTIVE and MULTI-GENERATION are larger than 5 ROOM.\n"
            "- A single floor N means min_storey=N and max_storey=N. 'At least floor N' sets only min_storey.\n"
            "- min_area/max_area are floor area in square metres.\n"
            "- min_lease_years is the minimum remaining lease in years.\n"
            "- Prices are plain SGD numbers ('260k' is 260000). For 'around A-B' use A and B as the bounds.\n"
            "- Use null for numbers not mentioned and [] for lists with nothing.\n"
            f"- firm lists the criteria the buyer treats as must-haves, chosen from {json.dumps(CRITERION_NAMES)}. "
            "'At least', 'minimum' and 'must' are firm; 'around' and 'ideally' are preferences. "
            "If unclear, treat the criterion as firm.\n"
            "- unresolved lists short phrases from the request you could not turn into a criterion.\n"
            f"Buyer request: {json.dumps(query)}"
        )

    def validate(self, data) -> tuple[bool, str]:
        if not isinstance(data, dict):
            return False, "response is not a JSON object"
        for key in self._LIST_KEYS:
            if not isinstance(data.get(key), list) or not all(isinstance(item, str) for item in data[key]):
                return False, f"'{key}' must be a list of strings"
        for key in self._NUMBER_KEYS:
            if data.get(key) is not None and not JsonReply.is_number(data[key]):
                return False, f"'{key}' must be a number or null"
        return True, ""
