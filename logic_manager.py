"""Logic Manager: validates AI-parsed criteria and applies the business rules.

Layer 3 of the pipeline. Pure functions only: no printing, no files, no API calls.
Rules are evaluated in order; the first match sets the label, flags accumulate.
"""

THIN_EVIDENCE_COUNT = 5          # if the number of flats that appear is below 5, the result is "thin evidence", too few to be sure
WELL_SUPPORTED_COUNT = 20        # if the number of flats that appear is 20 and aboove, the result is "well supported"
EVIDENCE_FULL_COUNT = 10         # evidence score is matching sales / 10, capped at 1.0 (10+ sales = full marks)
HIGH_CONFIDENCE = 0.70           # to reach 0.70 (high), you need at least 7 sales (7 ÷ 10 = 0.7)
LOW_CONFIDENCE = 0.50            # to reach 0.50 (not low), you need at least 5 sales (5 ÷ 10 = 0.5).
LEASE_ADVISORY_YEARS = 60        # warning if matching flats have under 60 years left on the lease

LABEL_BUDGET = "Budget unrealistic"        # too few matches and price is the main problem
LABEL_NO_MATCHES = "No matches"            # zero matching sales
LABEL_INSUFFICIENT = "Insufficient data"   # 1 to 4 matching sales, too few to judge
LABEL_LOW_CONFIDENCE = "Low confidence"    # AI failed or confidence below 0.50
LABEL_ACHIEVABLE = "Achievable"            # 20+ matching sales and confidence 0.70 or above
LABEL_TIGHT = "Tight but viable"           # everything else: possible but not strongly supported

FLAG_LEASE = "Lease advisory: median remaining lease of matching flats is under 60 years."  # extra warning, shown alongside any label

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

def to_number(value):
    """Convert a value to a number, or None if it is missing or not numeric."""
    if value is None or isinstance(value, bool):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None

def active_criteria(criteria):
    """Names of the criteria the buyer actually specified, in a fixed order."""
    names = []
    for name, fields in CRITERION_FIELDS.items():
        for field in fields:
            value = criteria.get(field)
            if value not in (None, []):
                names.append(name)
                break
    return names
 
def needs_relaxation(match_count):
    """True when the result is empty or thin, so the binding constraint must be found."""
    return match_count < THIN_EVIDENCE_COUNT    # fewer than 5 matching sales: trigger relaxation to find which criteria is too strict
