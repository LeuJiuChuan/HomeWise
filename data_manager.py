"""Data Manager: loads HDB transactions, filters and aggregates them, persists JSON.

Layer 4 of the pipeline. No printing, no AI calls and no business rules live here.
Every function returns values (or an error string) instead of raising to the caller.
"""

import csv
import re
from typing import Optional

REQUIRED_COLUMNS = [
    "month", "town", "flat_type", "block", "street_name", "storey_range",
    "floor_area_sqm", "flat_model", "lease_commence_date",
    "remaining_lease", "resale_price",
]
LEASE_YEARS_PATTERN = re.compile(r"(\d+)\s*year")
LEASE_MONTHS_PATTERN = re.compile(r"(\d+)\s*month")
STOREY_PATTERN = re.compile(r"\s*(\d+)\s+TO\s+(\d+)\s*")
MONTH_PATTERN = re.compile(r"\d{4}-\d{2}")

# PARSING----------------------------------------------------------------------------------

def parse_lease_months(text: str) -> Optional[int]:
    """Convert text such as '61 years 04 months' or '63 years' to total months."""
    years = LEASE_YEARS_PATTERN.search(text)
    months = LEASE_MONTHS_PATTERN.search(text)
    if not years and not months:
        return None
    return (int(years.group(1)) if years else 0) * 12 + (int(months.group(1)) if months else 0)


def parse_storey_band(text: str) -> Optional[tuple[int, int]]:
    """Convert '07 TO 09' to (7, 9). Returns None when the text is malformed."""
    found = STOREY_PATTERN.fullmatch(text.upper())
    if not found:
        return None
    return int(found.group(1)), int(found.group(2))

def month_to_index(month: str) -> int:
    """Convert 'YYYY-MM' to a single integer so months can be compared by distance."""
    year, month_number = month.split("-")
    return int(year) * 12 + int(month_number) - 1
