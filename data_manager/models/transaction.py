from typing import Optional

from data_manager.parsing.record_parser import RecordParser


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
