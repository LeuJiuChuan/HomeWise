"""Data Manager: loads HDB transactions, filters and aggregates them, persists JSON.

Layer 4 of the pipeline. No printing, no AI calls and no business rules live here.
Every function returns values (or an error string) instead of raising to the caller.
"""

import csv
import re

REQUIRED_COLUMNS = [
    "month", "town", "flat_type", "block", "street_name", "storey_range",
    "floor_area_sqm", "flat_model", "lease_commence_date",
    "remaining_lease", "resale_price",
]
LEASE_YEARS_PATTERN = re.compile(r"(\d+)\s*year")
LEASE_MONTHS_PATTERN = re.compile(r"(\d+)\s*month")
STOREY_PATTERN = re.compile(r"\s*(\d+)\s+TO\s+(\d+)\s*")
MONTH_PATTERN = re.compile(r"\d{4}-\d{2}")

#PARSING----------------------------------------------------------------------------------

def parse_lease_years(text):
    try:
        parts = text.strip().split()
        years = int(parts[0])
        months = int(parts[2]) if len(parts) > 2 else 0
        return years + months / 12
    except (ValueError, IndexError, AttributeError):
        return None


def parse_storey_low(text):
    try:
        return int(text.split(" TO ")[0])
    except (ValueError, AttributeError):
        return None

def load_records(path=DATA_FILE):
    records = []
    try:
        with open(path, newline="", encoding="utf-8-sig") as f:
            for row in csv.DictReader(f):
                lease = parse_lease_years(row.get("remaining_lease", ""))
                storey = parse_storey_low(row.get("storey_range", ""))
                try:
                    sqm = float(row["floor_area_sqm"])
                    price = float(row["resale_price"])
                except (KeyError, ValueError):
                    continue
                if lease is None or storey is None or sqm <= 0:
                    continue
                row["_lease_years"] = lease
                row["_storey_low"] = storey
                row["_sqm"] = sqm
                row["_price"] = price
                row["_price_psm"] = price / sqm
                records.append(row)
    except (OSError, csv.Error):
        return []
    return records

if __name__ == "__main__":
    print(len(load_records()))   # expect 18278