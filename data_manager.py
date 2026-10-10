"""Data Manager: loads HDB transactions, filters and aggregates them, persists JSON.

Layer 4 of the pipeline. No printing, no AI calls and no business rules live here.
Every function returns values (or an error string) instead of raising to the caller.
"""

import csv
import re
import os
import statistics
import hashlib
import json
from collections import Counter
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

def build_record(row: dict) -> Optional[dict]:
    """Turn one CSV row into a clean record, or None if the row is unusable."""
    try:
        month = row["month"].strip()
        storey = parse_storey_band(row["storey_range"])
        lease_months = parse_lease_months(row["remaining_lease"])
        area = float(row["floor_area_sqm"])
        price = float(row["resale_price"])
        commence = int(row["lease_commence_date"])
        town = row["town"].strip().upper()
        flat_type = row["flat_type"].strip().upper()
    except (KeyError, ValueError, AttributeError):
        return None
    if not MONTH_PATTERN.fullmatch(month) or storey is None or lease_months is None:
        return None
    if area <= 0 or price <= 0 or not town or not flat_type:
        return None
    return {
        "month": month,
        "month_index": month_to_index(month),
        "town": town,
        "flat_type": flat_type,
        "block": row["block"].strip(),
        "street_name": row["street_name"].strip(),
        "storey_range": row["storey_range"].strip(),
        "storey_low": storey[0],
        "storey_high": storey[1],
        "floor_area_sqm": area,
        "flat_model": row["flat_model"].strip(),
        "lease_commence_date": commence,
        "remaining_lease": row["remaining_lease"].strip(),
        "lease_months": lease_months,
        "resale_price": price,
        "price_per_sqm": price / area,
    }

#LOADING----------------------------------------------------------------------------------

def load_transactions(path: str) -> tuple[list[dict], str]:
    """Load the resale CSV. Returns (records, warning); never raises.

    A missing, unreadable or malformed file gives an empty list and a message.
    """
    if not os.path.isfile(path):
        return [], f"Data file not found: {path}"
    records: list[dict] = []
    skipped = 0
    try:
        with open(path, "r", encoding="utf-8-sig", newline="") as file:
            reader = csv.DictReader(file)
            missing = [name for name in REQUIRED_COLUMNS if name not in (reader.fieldnames or [])]
            if missing:
                return [], "Data file is missing columns: " + ", ".join(missing)
            for row in reader:
                record = build_record(row)
                if record is None:
                    skipped += 1
                else:
                    records.append(record)
    except (OSError, UnicodeDecodeError, csv.Error) as error:
        return [], f"Could not read data file: {error}"
    if not records:
        return [], "Data file contains no usable rows."
    warning = f"Skipped {skipped} malformed rows." if skipped else ""
    return records, warning

def month_range(records: list[dict]) -> tuple[str, str]:
    """Return the (earliest, latest) 'YYYY-MM' month present in the records."""
    months = [record["month"] for record in records]
    return min(months), max(months)

def recent_records(records: list[dict], months: int = 12) -> list[dict]:
    """Keep records from the latest `months` months in the data (not today's date)."""

    if not records:
        return []
    latest = max(record["month_index"] for record in records)
    return [record for record in records if record["month_index"] > latest - months]

def get_vocabulary(records: list[dict]) -> dict:
    """List the towns, flat types and storey bands that exist in the data."""
    return {
        "towns": sorted({record["town"] for record in records}),
        "flat_types": sorted({record["flat_type"] for record in records}),
        "storey_bands": sorted({record["storey_range"] for record in records}),
    }

#searching and filtering----------------------------------------------------------------------------------

def matches_criteria(record: dict, criteria: dict, skip: Optional[str] = None) -> bool:
    """True if the record satisfies every criterion except the one named in `skip`."""
    if skip != "town" and criteria.get("towns") and record["town"] not in criteria["towns"]:
        return False
    if skip != "flat_type" and criteria.get("flat_types") and record["flat_type"] not in criteria["flat_types"]:
        return False
    if skip != "storey":
        low, high = criteria.get("min_storey"), criteria.get("max_storey")
        if low is not None and record["storey_high"] < low:
            return False
        if high is not None and record["storey_low"] > high:
            return False
    if skip != "floor_area":
        low, high = criteria.get("min_area"), criteria.get("max_area")
        if low is not None and record["floor_area_sqm"] < low:
            return False
        if high is not None and record["floor_area_sqm"] > high:
            return False
    if skip != "lease":
        low = criteria.get("min_lease_years")
        if low is not None and record["lease_months"] < low * 12:
            return False
    if skip != "price":
        low, high = criteria.get("min_price"), criteria.get("max_price")
        if low is not None and record["resale_price"] < low:
            return False
        if high is not None and record["resale_price"] > high:
            return False
    return True


def filter_transactions(records: list[dict], criteria: dict, skip: Optional[str] = None) -> list[dict]:
    """Return the records that satisfy the criteria (optionally ignoring one criterion)."""
    return [record for record in records if matches_criteria(record, criteria, skip)]


def percentile(sorted_values: list[float], pct: float) -> Optional[float]:
    """Linear-interpolated percentile of an already sorted list."""
    if not sorted_values:
        return None
    if len(sorted_values) == 1:
        return sorted_values[0]
    position = (len(sorted_values) - 1) * pct / 100
    lower = int(position)
    upper = min(lower + 1, len(sorted_values) - 1)
    return sorted_values[lower] + (sorted_values[upper] - sorted_values[lower]) * (position - lower)


def most_common(values: list[str]) -> str:
    """Most frequent value; ties are broken alphabetically so results never vary."""
    counts = Counter(values)
    return sorted(counts.items(), key=lambda item: (-item[1], item[0]))[0][0]


def compute_stats(matches: list[dict]) -> dict:
    """Summarise a set of matching transactions. Empty input gives {'count': 0}."""
    count = len(matches)
    if count == 0:
        return {"count": 0}
    prices = sorted(record["resale_price"] for record in matches)
    per_sqm = sorted(record["price_per_sqm"] for record in matches)
    median_price = statistics.median(prices)
    representative = min(
        matches,
        key=lambda r: (abs(r["resale_price"] - median_price), -r["month_index"], r["block"], r["street_name"]),
    )
    return {
        "count": count,
        "price": {
            "min": round(prices[0]),
            "p25": round(percentile(prices, 25)),
            "median": round(median_price),
            "p75": round(percentile(prices, 75)),
            "max": round(prices[-1]),
        },
        "price_per_sqm": {
            "p25": round(percentile(per_sqm, 25)),
            "median": round(statistics.median(per_sqm)),
            "p75": round(percentile(per_sqm, 75)),
        },
        "median_floor_area_sqm": round(statistics.median(r["floor_area_sqm"] for r in matches), 1),
        "median_lease_years": round(statistics.median(r["lease_months"] for r in matches) / 12, 1),
        "common_town": most_common([r["town"] for r in matches]),
        "common_flat_type": most_common([r["flat_type"] for r in matches]),
        "common_flat_model": most_common([r["flat_model"] for r in matches]),
        "typical_storey_band": most_common([r["storey_range"] for r in matches]),
        "representative": {
            "month": representative["month"],
            "town": representative["town"],
            "flat_type": representative["flat_type"],
            "block": representative["block"],
            "street_name": representative["street_name"],
            "storey_range": representative["storey_range"],
            "floor_area_sqm": representative["floor_area_sqm"],
            "remaining_lease": representative["remaining_lease"],
            "resale_price": round(representative["resale_price"]),
        },
    }


def relaxation_report(records: list[dict], criteria: dict, names: list[str]) -> list[dict]:
    """For each named criterion, count the matches if that criterion alone were dropped."""
    firm = criteria.get("firm", [])
    report = []
    for name in names:
        stats = compute_stats(filter_transactions(records, criteria, skip=name))
        report.append({
            "criterion": name,
            "firm": name in firm,
            "matches_if_relaxed": stats["count"],
            "median_price": stats.get("price", {}).get("median"),
            "median_lease_years": stats.get("median_lease_years"),
            "median_floor_area_sqm": stats.get("median_floor_area_sqm"),
            "typical_storey_band": stats.get("typical_storey_band"),
        })
    return report

#Persistence----------------------------------------------------------------------------------


def make_query_id(query: str) -> str:
    """Stable short id for a query (case and spacing ignored)."""
    normalised = " ".join(query.lower().split())
    return hashlib.sha1(normalised.encode("utf-8")).hexdigest()[:12]


def load_json_file(path: str, default):
    """Read a JSON file. Missing gives (default, ''); corrupt is set aside, not fatal."""
    if not os.path.isfile(path):
        return default, ""
    try:
        with open(path, "r", encoding="utf-8") as file:
            data = json.load(file)
    except (OSError, json.JSONDecodeError, UnicodeDecodeError):
        backup = path + ".corrupt"
        try:
            os.replace(path, backup)
        except OSError:
            backup = "(could not back it up)"
        return default, f"{os.path.basename(path)} was unreadable and was set aside: {backup}"
    if not isinstance(data, type(default)):
        return default, f"{os.path.basename(path)} had an unexpected format and was ignored."
    return data, ""


def save_json_file(path: str, data) -> Optional[str]:
    """Write JSON atomically (temp file then rename). Returns an error message or None."""
    temp_path = path + ".tmp"
    try:
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        with open(temp_path, "w", encoding="utf-8") as file:
            json.dump(data, file, indent=2, sort_keys=True, ensure_ascii=False)
        os.replace(temp_path, path)
    except (OSError, TypeError) as error:
        return f"Could not save {os.path.basename(path)}: {error}"
    return None


def load_results(path: str) -> tuple[list[dict], str]:
    """Load saved search results. Returns (results, warning)."""
    return load_json_file(path, [])


def upsert_result(results: list[dict], entry: dict) -> list[dict]:
    """Replace the saved entry with the same query_id, or add a new one."""
    kept = [item for item in results if item.get("query_id") != entry["query_id"]]
    kept.append(entry)
    return kept


def save_results(path: str, results: list[dict]) -> Optional[str]:
    """Persist all results to JSON."""
    return save_json_file(path, results)


def query_results(results: list[dict], town: str = "", flat_type: str = "", label: str = "") -> list[dict]:
    """Filter saved results by town, flat type and/or outcome label (blank = any)."""
    found = []
    for entry in results:
        criteria = entry.get("criteria", {})
        if town and town.upper() not in criteria.get("towns", []):
            continue
        if flat_type and flat_type.upper() not in criteria.get("flat_types", []):
            continue
        if label and label.lower() not in entry.get("result", {}).get("label", "").lower():
            continue
        found.append(entry)
    return found


def load_cache(path: str) -> tuple[dict, str]:
    """Load the AI response cache (query -> validated response)."""
    return load_json_file(path, {})


def save_cache(path: str, cache: dict) -> Optional[str]:
    """Persist the AI response cache."""
    return save_json_file(path, cache)