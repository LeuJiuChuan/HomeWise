"""Formatter: display text helpers for money, criteria lines and criteria summaries."""


class Formatter:
    """Display text helpers. Static, because they need no state."""

    @staticmethod
    def money(value) -> str:
        """Format number in Singapore dollars, e.g. $350,000"""
        if value is None:
            return "n/a"
        return f"${value:,.0f}"  # 0 decimal

    @staticmethod
    def _bound(value) -> str:
        """'any' for a missing end of a range; :g removes unnecessary decimals, e.g. 7.0 -> 7"""
        return "any" if value is None else f"{value:g}"

    @staticmethod
    def criteria_lines(criteria: dict) -> list[str]:
        """Describe the parsed criteria as readable lines, marking firm requirements."""
        firm = criteria.get("firm", [])

        def tag(name):
            return " (firm)" if name in firm else " (preference)"

        lines = []
        if criteria.get("towns"):
            lines.append("Town: " + ", ".join(criteria["towns"]) + tag("town"))
        if criteria.get("flat_types"):
            lines.append("Flat type: " + ", ".join(criteria["flat_types"]) + tag("flat_type"))
        if criteria.get("min_storey") is not None or criteria.get("max_storey") is not None:
            low, high = criteria.get("min_storey"), criteria.get("max_storey")
            lines.append(f"Storey: {Formatter._bound(low)} to {Formatter._bound(high)}" + tag("storey"))
        if criteria.get("min_area") is not None or criteria.get("max_area") is not None:
            low, high = criteria.get("min_area"), criteria.get("max_area")
            lines.append(f"Floor area (sqm): {Formatter._bound(low)} to {Formatter._bound(high)}" + tag("floor_area"))
        if criteria.get("min_lease_years") is not None:
            lines.append(f"Remaining lease: at least {criteria['min_lease_years']:g} years" + tag("lease"))
        if criteria.get("min_price") is not None or criteria.get("max_price") is not None:
            low, high = criteria.get("min_price"), criteria.get("max_price")
            lines.append(f"Price: {Formatter.money(low) if low is not None else 'any'}"
                         f" to {Formatter.money(high) if high is not None else 'any'}" + tag("price"))
        return lines

    @staticmethod
    def criteria_summary(criteria: dict) -> str:
        """One-line summary of the parsed criteria, for the past-searches list."""
        parts = []
        if criteria.get("towns"):
            parts.append(", ".join(criteria["towns"]))
        if criteria.get("flat_types"):
            parts.append(", ".join(criteria["flat_types"]))
        if criteria.get("min_storey") is not None or criteria.get("max_storey") is not None:
            low, high = criteria.get("min_storey"), criteria.get("max_storey")
            parts.append(f"storey {Formatter._bound(low)}-{Formatter._bound(high)}")
        if criteria.get("min_area") is not None:
            parts.append(f"min {criteria['min_area']:g} sqm")
        if criteria.get("min_lease_years") is not None:
            parts.append(f"lease {criteria['min_lease_years']:g}+ yrs")
        if criteria.get("min_price") is not None or criteria.get("max_price") is not None:
            low, high = criteria.get("min_price"), criteria.get("max_price")
            parts.append(f"{Formatter.money(low) if low is not None else 'any'} to "
                         f"{Formatter.money(high) if high is not None else 'any'}")
        return " | ".join(parts)
