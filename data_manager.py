import csv
import hashlib
import json
import os
import re
import statistics
from abc import ABC, abstractmethod
from collections import Counter
from typing import Optional


# PARSING ---------------------------------------------------------------------------------

class RecordParser:
    """Converts raw CSV text fields into numbers. Stateless, so all methods are static."""

    _LEASE_YEARS = re.compile(r"(\d+)\s*year")
    _LEASE_MONTHS = re.compile(r"(\d+)\s*month")
    _STOREY = re.compile(r"\s*(\d+)\s+TO\s+(\d+)\s*")
    _MONTH = re.compile(r"\d{4}-\d{2}")

    @staticmethod
    def parse_lease_months(text: str) -> Optional[int]:
        """Convert text such as '61 years 04 months' or '63 years' to total months."""
        years = RecordParser._LEASE_YEARS.search(text)
        months = RecordParser._LEASE_MONTHS.search(text)
        if not years and not months:
            return None
        return (int(years.group(1)) if years else 0) * 12 + (int(months.group(1)) if months else 0)

    @staticmethod
    def parse_storey_band(text: str) -> Optional[tuple[int, int]]:
        """Convert '07 TO 09' to (7, 9). Returns None when the text is malformed."""
        found = RecordParser._STOREY.fullmatch(text.upper())
        if not found:
            return None
        return int(found.group(1)), int(found.group(2))

    @staticmethod
    def is_valid_month(month: str) -> bool:
        """True for text shaped like 'YYYY-MM'."""
        return RecordParser._MONTH.fullmatch(month) is not None

    @staticmethod
    def month_to_index(month: str) -> int:
        """Convert 'YYYY-MM' to a single integer so months can be compared by distance."""
        year, month_number = month.split("-")
        return int(year) * 12 + int(month_number) - 1


# DOMAIN: ONE TRANSACTION ------------------------------------------------------------------

class Transaction:
    """One clean resale transaction. Attributes are read-only properties."""

    def __init__(self, month: str, town: str, flat_type: str, block: str, street_name: str,
                 storey_range: str, storey_low: int, storey_high: int, floor_area_sqm: float,
                 flat_model: str, lease_commence_date: int, remaining_lease: str,
                 lease_months: int, resale_price: float):
        self._month = month
        self._month_index = RecordParser.month_to_index(month)
        self._town = town
        self._flat_type = flat_type
        self._block = block
        self._street_name = street_name
        self._storey_range = storey_range
        self._storey_low = storey_low
        self._storey_high = storey_high
        self._floor_area_sqm = floor_area_sqm
        self._flat_model = flat_model
        self._lease_commence_date = lease_commence_date
        self._remaining_lease = remaining_lease
        self._lease_months = lease_months
        self._resale_price = resale_price

    REQUIRED_COLUMNS = [
        "month", "town", "flat_type", "block", "street_name", "storey_range",
        "floor_area_sqm", "flat_model", "lease_commence_date",
        "remaining_lease", "resale_price",
    ]

    @classmethod
    def from_csv_row(cls, row: dict) -> Optional["Transaction"]:
        """Build a Transaction from one CSV row, or None if the row is unusable."""
        try:
            month = row["month"].strip()
            storey = RecordParser.parse_storey_band(row["storey_range"])
            lease_months = RecordParser.parse_lease_months(row["remaining_lease"])
            area = float(row["floor_area_sqm"])
            price = float(row["resale_price"])
            commence = int(row["lease_commence_date"])
            town = row["town"].strip().upper()
            flat_type = row["flat_type"].strip().upper()
            block = row["block"].strip()
            street_name = row["street_name"].strip()
            storey_range = row["storey_range"].strip()
            flat_model = row["flat_model"].strip()
            remaining_lease = row["remaining_lease"].strip()
        except (KeyError, ValueError, AttributeError):
            return None
        if not RecordParser.is_valid_month(month) or storey is None or lease_months is None:
            return None
        if area <= 0 or price <= 0 or not town or not flat_type:
            return None
        return cls(month, town, flat_type, block, street_name, storey_range,
                   storey[0], storey[1], area, flat_model, commence,
                   remaining_lease, lease_months, price)

    @property
    def month(self) -> str:
        return self._month

    @property
    def month_index(self) -> int:
        return self._month_index

    @property
    def town(self) -> str:
        return self._town

    @property
    def flat_type(self) -> str:
        return self._flat_type

    @property
    def block(self) -> str:
        return self._block

    @property
    def street_name(self) -> str:
        return self._street_name

    @property
    def storey_range(self) -> str:
        return self._storey_range

    @property
    def storey_low(self) -> int:
        return self._storey_low

    @property
    def storey_high(self) -> int:
        return self._storey_high

    @property
    def floor_area_sqm(self) -> float:
        return self._floor_area_sqm

    @property
    def flat_model(self) -> str:
        return self._flat_model

    @property
    def remaining_lease(self) -> str:
        return self._remaining_lease

    @property
    def lease_months(self) -> int:
        return self._lease_months

    @property
    def resale_price(self) -> float:
        return self._resale_price

    @property
    def price_per_sqm(self) -> float:
        """Derived value, so it can never get out of step with price or area."""
        return self._resale_price / self._floor_area_sqm

    def to_summary(self) -> dict:
        """The fields shown for a 'representative' transaction in the results."""
        return {
            "month": self._month,
            "town": self._town,
            "flat_type": self._flat_type,
            "block": self._block,
            "street_name": self._street_name,
            "storey_range": self._storey_range,
            "floor_area_sqm": self._floor_area_sqm,
            "remaining_lease": self._remaining_lease,
            "resale_price": round(self._resale_price),
        }


# DOMAIN: SEARCH CRITERIA (polymorphic filters) --------------------------------------------

class Criterion(ABC):
    """One search filter. Every subclass answers the same question: does this flat pass?"""

    def __init__(self, name: str):
        self._name = name

    @property
    def name(self) -> str:
        """The name used by 'skip' and by the relaxation report, e.g. 'town'."""
        return self._name

    @abstractmethod
    def matches(self, transaction: Transaction) -> bool:
        """True if the transaction satisfies this criterion."""


class MembershipCriterion(Criterion):
    """Passes when the transaction's value is one of the allowed values."""

    def __init__(self, name: str, allowed: list[str]):
        super().__init__(name)
        self._allowed = set(allowed)

    @abstractmethod
    def _value(self, transaction: Transaction) -> str:
        """Which field of the transaction to check."""

    def matches(self, transaction: Transaction) -> bool:
        return self._value(transaction) in self._allowed


class TownCriterion(MembershipCriterion):
    def __init__(self, towns: list[str]):
        super().__init__("town", towns)

    def _value(self, transaction: Transaction) -> str:
        return transaction.town


class FlatTypeCriterion(MembershipCriterion):
    def __init__(self, flat_types: list[str]):
        super().__init__("flat_type", flat_types)

    def _value(self, transaction: Transaction) -> str:
        return transaction.flat_type


class RangeCriterion(Criterion):
    """Passes when one number lies between low and high (None = no limit, inclusive)."""

    def __init__(self, name: str, low: Optional[float], high: Optional[float]):
        super().__init__(name)
        self._low = low
        self._high = high

    @abstractmethod
    def _value(self, transaction: Transaction) -> float:
        """Which number of the transaction to check."""

    def matches(self, transaction: Transaction) -> bool:
        value = self._value(transaction)
        if self._low is not None and value < self._low:
            return False
        if self._high is not None and value > self._high:
            return False
        return True


class AreaCriterion(RangeCriterion):
    def __init__(self, low: Optional[float], high: Optional[float]):
        super().__init__("floor_area", low, high)

    def _value(self, transaction: Transaction) -> float:
        return transaction.floor_area_sqm


class PriceCriterion(RangeCriterion):
    def __init__(self, low: Optional[float], high: Optional[float]):
        super().__init__("price", low, high)

    def _value(self, transaction: Transaction) -> float:
        return transaction.resale_price


class LeaseCriterion(RangeCriterion):
    """Minimum remaining lease. The buyer speaks in years; the data is in months."""

    def __init__(self, min_years: float):
        super().__init__("lease", min_years * 12, None)

    def _value(self, transaction: Transaction) -> float:
        return transaction.lease_months


class StoreyCriterion(Criterion):
    """Passes when the flat's storey band overlaps the wanted storeys."""

    def __init__(self, low: Optional[float], high: Optional[float]):
        super().__init__("storey")
        self._low = low
        self._high = high

    def matches(self, transaction: Transaction) -> bool:
        if self._low is not None and transaction.storey_high < self._low:
            return False
        if self._high is not None and transaction.storey_low > self._high:
            return False
        return True


class SearchCriteria:
    """The buyer's validated criteria, made of Criterion objects (composition).

    Built from the dict that logic_manager returns, and still gives that dict back
    with to_dict(), so ai_manager / io_manager / the saved results do not change.
    """

    def __init__(self, raw: dict):
        self._raw = dict(raw)
        self._criteria = self._build(raw)

    @staticmethod
    def _build(raw: dict) -> list[Criterion]:
        """Create one Criterion per filter the buyer actually set."""
        built: list[Criterion] = []
        if raw.get("towns"):
            built.append(TownCriterion(raw["towns"]))
        if raw.get("flat_types"):
            built.append(FlatTypeCriterion(raw["flat_types"]))
        if raw.get("min_storey") is not None or raw.get("max_storey") is not None:
            built.append(StoreyCriterion(raw.get("min_storey"), raw.get("max_storey")))
        if raw.get("min_area") is not None or raw.get("max_area") is not None:
            built.append(AreaCriterion(raw.get("min_area"), raw.get("max_area")))
        if raw.get("min_lease_years") is not None:
            built.append(LeaseCriterion(raw["min_lease_years"]))
        if raw.get("min_price") is not None or raw.get("max_price") is not None:
            built.append(PriceCriterion(raw.get("min_price"), raw.get("max_price")))
        return built

    @property
    def firm(self) -> list[str]:
        """Criteria the buyer said must not be relaxed."""
        return list(self._raw.get("firm", []))

    def matches(self, transaction: Transaction, skip: Optional[str] = None) -> bool:
        """True if the transaction passes every criterion except the one named in skip."""
        return all(c.matches(transaction) for c in self._criteria if c.name != skip)

    def to_dict(self) -> dict:
        return dict(self._raw)


# STATISTICS --------------------------------------------------------------------------------

class SearchResult:
    """Summary statistics for one set of matching transactions."""

    def __init__(self, count: int, details: Optional[dict] = None):
        self._count = count
        self._details = details or {}

    @property
    def count(self) -> int:
        return self._count

    def get(self, key: str, default=None):
        """Read one figure, e.g. result.get('median_lease_years')."""
        return self._details.get(key, default)

    def to_dict(self) -> dict:
        """Same dict shape as Part 1's compute_stats (empty input gives {'count': 0})."""
        return {"count": self._count, **self._details}


class StatsCalculator:
    """Turns a list of Transactions into a SearchResult."""

    @staticmethod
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

    @staticmethod
    def most_common(values: list[str]) -> str:
        """Most frequent value; ties are broken alphabetically so results never vary."""
        counts = Counter(values)
        return sorted(counts.items(), key=lambda item: (-item[1], item[0]))[0][0]

    def compute(self, matches: list[Transaction]) -> SearchResult:
        """Summarise a set of matching transactions."""
        count = len(matches)
        if count == 0:
            return SearchResult(0)
        prices = sorted(t.resale_price for t in matches)
        per_sqm = sorted(t.price_per_sqm for t in matches)
        median_price = statistics.median(prices)
        representative = min(
            matches,
            key=lambda t: (abs(t.resale_price - median_price), -t.month_index, t.block, t.street_name),
        )
        return SearchResult(count, {
            "price": {
                "min": round(prices[0]),
                "p25": round(self.percentile(prices, 25)),
                "median": round(median_price),
                "p75": round(self.percentile(prices, 75)),
                "max": round(prices[-1]),
            },
            "price_per_sqm": {
                "p25": round(self.percentile(per_sqm, 25)),
                "median": round(statistics.median(per_sqm)),
                "p75": round(self.percentile(per_sqm, 75)),
            },
            "median_floor_area_sqm": round(statistics.median(t.floor_area_sqm for t in matches), 1),
            "median_lease_years": round(statistics.median(t.lease_months for t in matches) / 12, 1),
            "common_town": self.most_common([t.town for t in matches]),
            "common_flat_type": self.most_common([t.flat_type for t in matches]),
            "common_flat_model": self.most_common([t.flat_model for t in matches]),
            "typical_storey_band": self.most_common([t.storey_range for t in matches]),
            "representative": representative.to_summary(),
        })


# DATASET AND LOADING -----------------------------------------------------------------------

class TransactionDataset:
    """A collection of Transactions (aggregation: the Transactions exist on their own)."""

    def __init__(self, transactions: list[Transaction]):
        self._transactions = list(transactions)

    def __len__(self) -> int:
        return len(self._transactions)

    def is_empty(self) -> bool:
        return not self._transactions

    def recent(self, months: int = 12) -> "TransactionDataset":
        """Keep transactions from the latest `months` months in the data (not today's date)."""
        if not self._transactions:
            return TransactionDataset([])
        latest = max(t.month_index for t in self._transactions)
        return TransactionDataset([t for t in self._transactions if t.month_index > latest - months])

    def month_range(self) -> tuple[str, str]:
        """Return the (earliest, latest) 'YYYY-MM' month present."""
        months = [t.month for t in self._transactions]
        return min(months), max(months)

    def vocabulary(self) -> dict:
        """List the towns, flat types and storey bands that exist in the data."""
        return {
            "towns": sorted({t.town for t in self._transactions}),
            "flat_types": sorted({t.flat_type for t in self._transactions}),
            "storey_bands": sorted({t.storey_range for t in self._transactions}),
        }

    def filter(self, criteria: SearchCriteria, skip: Optional[str] = None) -> list[Transaction]:
        """Return the transactions that satisfy the criteria (optionally ignoring one)."""
        return [t for t in self._transactions if criteria.matches(t, skip)]
    
    @staticmethod
    def newest(matches: list[Transaction], count: int = 5) -> list[dict]:
        """The `count` most recent sales, newest first, as plain dicts for display and the AI."""
        newest_first = sorted(matches, key=lambda sale: sale.month, reverse=True)
        return [sale.to_summary() for sale in newest_first[:count]]


class CsvTransactionLoader:
    """Reads the resale CSV file into a TransactionDataset. Never raises."""

    def __init__(self, path: str):
        self._path = path

    def load(self) -> tuple[TransactionDataset, str]:
        """Returns (dataset, warning). A bad file gives an empty dataset and a message."""
        if not os.path.isfile(self._path):
            return TransactionDataset([]), f"Data file not found: {self._path}"
        transactions: list[Transaction] = []
        skipped = 0
        try:
            with open(self._path, "r", encoding="utf-8-sig", newline="") as file:
                reader = csv.DictReader(file)
                missing = [name for name in Transaction.REQUIRED_COLUMNS
                           if name not in (reader.fieldnames or [])]
                if missing:
                    return TransactionDataset([]), "Data file is missing columns: " + ", ".join(missing)
                for row in reader:
                    transaction = Transaction.from_csv_row(row)
                    if transaction is None:
                        skipped += 1
                    else:
                        transactions.append(transaction)
        except (OSError, UnicodeDecodeError, csv.Error) as error:
            return TransactionDataset([]), f"Could not read data file: {error}"
        if not transactions:
            return TransactionDataset([]), "Data file contains no usable rows."
        warning = f"Skipped {skipped} malformed rows." if skipped else ""
        return TransactionDataset(transactions), warning


# RELAXATION --------------------------------------------------------------------------------

class RelaxationAnalyser:
    """Counts the matches there would be if each criterion alone were dropped.

    Association: it uses a dataset and a calculator that are created elsewhere.
    """

    def __init__(self, dataset: TransactionDataset, calculator: StatsCalculator):
        self._dataset = dataset
        self._calculator = calculator

    def report(self, criteria: SearchCriteria, names: list[str]) -> list[dict]:
        firm = criteria.firm
        report = []
        for name in names:
            result = self._calculator.compute(self._dataset.filter(criteria, skip=name))
            report.append({
                "criterion": name,
                "firm": name in firm,
                "matches_if_relaxed": result.count,
                "median_price": result.get("price", {}).get("median"),
                "median_lease_years": result.get("median_lease_years"),
                "median_floor_area_sqm": result.get("median_floor_area_sqm"),
                "typical_storey_band": result.get("typical_storey_band"),
            })
        return report


# PERSISTENCE -------------------------------------------------------------------------------

class JsonFile:
    """One JSON file on disk: safe reading and atomic writing."""

    def __init__(self, path: str):
        self._path = path

    @property
    def name(self) -> str:
        return os.path.basename(self._path)

    def load(self, default):
        """Read the file. Missing gives (default, ''); corrupt is set aside, not fatal."""
        if not os.path.isfile(self._path):
            return default, ""
        try:
            with open(self._path, "r", encoding="utf-8") as file:
                data = json.load(file)
        except (OSError, json.JSONDecodeError, UnicodeDecodeError):
            backup = self._path + ".corrupt"
            try:
                os.replace(self._path, backup)
            except OSError:
                backup = "(could not back it up)"
            return default, f"{self.name} was unreadable and was set aside: {backup}"
        if not isinstance(data, type(default)):
            return default, f"{self.name} had an unexpected format and was ignored."
        return data, ""

    def save(self, data) -> Optional[str]:
        """Write atomically (temp file then rename). Returns an error message or None."""
        temp_path = self._path + ".tmp"
        try:
            os.makedirs(os.path.dirname(self._path) or ".", exist_ok=True)
            with open(temp_path, "w", encoding="utf-8") as file:
                json.dump(data, file, indent=2, sort_keys=True, ensure_ascii=False)
            os.replace(temp_path, self._path)
        except (OSError, TypeError) as error:
            return f"Could not save {self.name}: {error}"
        return None


class ResultStore(ABC):
    """Interface for saved searches. main.py only talks to this type, so another
    storage (e.g. a database) could be added later without changing main.py."""

    @staticmethod
    def make_query_id(query: str) -> str:
        """Stable short id for a query (case and spacing ignored)."""
        normalised = " ".join(query.lower().split())
        return hashlib.sha1(normalised.encode("utf-8")).hexdigest()[:12]

    @abstractmethod
    def load(self) -> str:
        """Read saved searches into the store. Returns a warning ('' if fine)."""

    @abstractmethod
    def save(self, entry: dict) -> Optional[str]:
        """Add the entry, or replace the one with the same query_id. Returns an error or None."""

    @abstractmethod
    def get_all(self) -> list[dict]:
        """Every saved search, oldest first."""

    @abstractmethod
    def update_note(self, query_id: str, note: str) -> Optional[str]:
        """Attach the buyer's note to a saved search. Returns an error or None."""

    @abstractmethod
    def delete(self, query_id: str) -> Optional[str]:
        """Remove a saved search. Returns an error or None."""

    def find(self, town: str = "", flat_type: str = "", label: str = "") -> list[dict]:
        """Filter saved searches by town, flat type and/or outcome label (blank = any).

        Written once here and inherited by every store, because it only needs get_all().
        """
        found = []
        for entry in self.get_all():
            criteria = entry.get("criteria", {})
            if town and town.upper() not in criteria.get("towns", []):
                continue
            if flat_type and flat_type.upper() not in criteria.get("flat_types", []):
                continue
            if label and label.lower() not in entry.get("result", {}).get("label", "").lower():
                continue
            found.append(entry)
        return found


class JsonResultStore(ResultStore):
    """Saved searches kept in results.json (composition: it owns its JsonFile)."""

    def __init__(self, path: str):
        self._file = JsonFile(path)
        self._entries: list[dict] = []

    def load(self) -> str:
        self._entries, warning = self._file.load([])
        return warning

    def save(self, entry: dict) -> Optional[str]:
        self._entries = [e for e in self._entries if e.get("query_id") != entry["query_id"]]
        self._entries.append(entry)
        return self._file.save(self._entries)

    def get_all(self) -> list[dict]:
        return list(self._entries)

    def update_note(self, query_id: str, note: str) -> Optional[str]:
        for entry in self._entries:
            if entry.get("query_id") == query_id:
                entry["note"] = note.strip()
                return self._file.save(self._entries)
        return f"No saved search with id {query_id}."

    def delete(self, query_id: str) -> Optional[str]:
        kept = [e for e in self._entries if e.get("query_id") != query_id]
        if len(kept) == len(self._entries):
            return f"No saved search with id {query_id}."
        self._entries = kept
        return self._file.save(self._entries)


class JsonCacheStore:
    """The AI response cache (query -> validated response) kept in ai_cache.json."""

    def __init__(self, path: str):
        self._file = JsonFile(path)

    def load(self) -> tuple[dict, str]:
        return self._file.load({})

    def save(self, cache: dict) -> Optional[str]:
        return self._file.save(cache)
