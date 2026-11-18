import re
from typing import Optional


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
