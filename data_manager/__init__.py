"""data_manager package: loads the resale data, filters it, summarises it and stores saved searches.

main.py keeps using `from data_manager import ...` exactly as before.
"""

from data_manager.parsing import (
    RecordParser,
)
from data_manager.models import (
    Transaction,
)
from data_manager.search import (
    Criterion,
    MembershipCriterion,
    RangeCriterion,
    TownCriterion,
    FlatTypeCriterion,
    AreaCriterion,
    PriceCriterion,
    LeaseCriterion,
    StoreyCriterion,
    SearchCriteria,
)
from data_manager.dataset import (
    TransactionDataset,
    CsvTransactionLoader,
)
from data_manager.analysis import (
    SearchResult,
    StatsCalculator,
    RelaxationAnalyser,
)
from data_manager.storage import (
    JsonFile,
    ResultStore,
    JsonResultStore,
    JsonCacheStore,
    PostgresConnection,
    PostgresResultStore,
    PostgresCacheStore,
    FallbackJsonResultStore,
    StoreFactory,
)

__all__ = [
    "RecordParser",
    "Transaction",
    "Criterion",
    "MembershipCriterion",
    "RangeCriterion",
    "TownCriterion",
    "FlatTypeCriterion",
    "AreaCriterion",
    "PriceCriterion",
    "LeaseCriterion",
    "StoreyCriterion",
    "SearchCriteria",
    "TransactionDataset",
    "CsvTransactionLoader",
    "SearchResult",
    "StatsCalculator",
    "RelaxationAnalyser",
    "JsonFile",
    "ResultStore",
    "JsonResultStore",
    "JsonCacheStore",
    "PostgresConnection",
    "PostgresResultStore",
    "PostgresCacheStore",
    "FallbackJsonResultStore",
    "StoreFactory",
]
