"""CriteriaValidator: checks AI-parsed criteria against the data and sane bounds."""

from typing import Optional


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
    NAME_FIELDS = (("towns", "town"), ("flat_types", "flat type"))

    # ----------------------------------------------------------- helpers ---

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

    # ------------------------------------------------------------ checks ---

    def _check_names(self, criteria: dict, vocabulary: dict, clean: dict,
                     notes: list[str], unresolved: list[str]) -> None:
        """Keep only towns / flat types that exist in the dataset (upper-cased, no duplicates)."""
        for key, label in self.NAME_FIELDS:
            for value in criteria.get(key, []):
                name = str(value).strip().upper()
                if name in vocabulary[key]:
                    if name not in clean[key]:
                        clean[key].append(name)
                else:
                    notes.append(f"Ignored unknown {label} '{value}'.")
                    unresolved.append(f"{label} '{value}'")

    def _check_bounds(self, criteria: dict, clean: dict,
                      notes: list[str], unresolved: list[str]) -> None:
        """Keep only numbers that fall inside their sane limits."""
        for field, (low, high) in self.BOUND_LIMITS.items():
            value = self.to_number(criteria.get(field))
            if value is not None and not low <= value <= high:
                notes.append(f"Ignored {field.replace('_', ' ')} {value:g}: outside {low:g} to {high:g}.")
                unresolved.append(field)
                value = None
            clean[field] = value

    def _check_pairs(self, clean: dict, notes: list[str], unresolved: list[str]) -> None:
        """Drop a min/max pair when the minimum is above the maximum."""
        for low_key, high_key in self.BOUND_PAIRS:
            if clean[low_key] is not None and clean[high_key] is not None and clean[low_key] > clean[high_key]:
                notes.append(f"Ignored {low_key} and {high_key}: minimum is above maximum.")
                unresolved.append(f"{low_key}/{high_key}")
                clean[low_key] = None
                clean[high_key] = None

    # ------------------------------------------------------- entry point ---

    def validate(self, criteria: dict, vocabulary: dict) -> tuple[dict, list[str], Optional[str]]:
        """Returns (clean_criteria, notes, error). Invalid values are dropped and recorded in
        'unresolved'; `error` is set only when no usable criterion remains."""
        notes = []
        unresolved = [str(item) for item in criteria.get("unresolved", [])]
        clean = {"towns": [], "flat_types": [], "unresolved": unresolved}

        self._check_names(criteria, vocabulary, clean, notes, unresolved)
        self._check_bounds(criteria, clean, notes, unresolved)
        self._check_pairs(clean, notes, unresolved)

        names = self.active_criteria(clean)
        clean["firm"] = [name for name in criteria.get("firm", []) if name in names]
        if not names:
            return clean, notes, "No usable search criteria were found in the request."
        return clean, notes, None
