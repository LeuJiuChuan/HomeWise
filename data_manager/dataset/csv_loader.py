import csv
import os

from data_manager.dataset.transaction_dataset import TransactionDataset
from data_manager.models.transaction import Transaction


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
