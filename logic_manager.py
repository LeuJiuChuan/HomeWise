"""Logic Manager: validates AI-parsed criteria and applies the business rules.

Layer 3 of the pipeline. Pure functions only: no printing, no files, no API calls.
Rules are evaluated in order; the first match sets the label, flags accumulate.
"""

THIN_EVIDENCE_COUNT = 5          # if the number of flats that appear is below 5, the result is "thin evidence", too few to be sure
WELL_SUPPORTED_COUNT = 20        # if the number of flats that appear is 20 and aboove, the result is "well supported"
EVIDENCE_FULL_COUNT = 10         # evidence score is matching sales / 10, capped at 1.0 (10+ sales = full marks)