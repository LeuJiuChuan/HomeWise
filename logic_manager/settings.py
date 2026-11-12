"""Thresholds shared by the validator, the confidence calculator and the rules."""

THIN_EVIDENCE_COUNT = 5          # below 5 matching flats the result is "thin evidence", too few to be sure
WELL_SUPPORTED_COUNT = 20        # 20 and above is "well supported"
EVIDENCE_FULL_COUNT = 10         # evidence score is matching sales / 10, capped at 1.0 (10+ sales = full marks)
HIGH_CONFIDENCE = 0.70           # to reach 0.70 (high), you need at least 7 sales (7 / 10 = 0.7)
LOW_CONFIDENCE = 0.50            # to reach 0.50 (not low), you need at least 5 sales (5 / 10 = 0.5)
LEASE_ADVISORY_YEARS = 60        # warning if matching flats have under 60 years left on the lease
MAX_ALTERNATIVE_TOWNS = 3        # suggest at most 3 other towns when the search falls short
