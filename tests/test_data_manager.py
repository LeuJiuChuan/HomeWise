"""Part 2 tests for data_manager classes (no API, files only in a temp folder).

Run all tests: python -m tests.test_scripts
Run only these tests: python -m tests.test_data_manager
"""

import csv
import os
import tempfile

from data_manager import (CsvTransactionLoader, JsonCacheStore, JsonResultStore, RelaxationAnalyser,
                          ResultStore, SearchCriteria, StatsCalculator, Transaction)

ROW = {"month": "2025-01", "town": "bedok", "flat_type": "4 room", "block": "1", "street_name": "ST",
       "storey_range": "07 TO 09", "floor_area_sqm": "90", "flat_model": "A",
       "lease_commence_date": "1990", "remaining_lease": "60 years 02 months", "resale_price": "450000"}


def write_csv(rows):
    path = os.path.join(tempfile.mkdtemp(), "flats.csv")
    with open(path, "w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=Transaction.REQUIRED_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    return path


def test_transaction_from_row():
    flat = Transaction.from_csv_row(ROW)
    assert flat.town == "BEDOK" and flat.flat_type == "4 ROOM"
    assert flat.lease_months == 722
    assert (flat.storey_low, flat.storey_high) == (7, 9)
    assert flat.price_per_sqm == 5000


def test_bad_rows_are_rejected():
    assert Transaction.from_csv_row({**ROW, "resale_price": "abc"}) is None
    assert Transaction.from_csv_row({**ROW, "storey_range": "7-9"}) is None
    assert Transaction.from_csv_row({**ROW, "month": "Jan 2025"}) is None


def test_criteria_filters_and_skip():
    flat = Transaction.from_csv_row(ROW)
    assert SearchCriteria({"towns": ["BEDOK"], "min_storey": 8}).matches(flat)   # 07-09 overlaps 8+
    assert not SearchCriteria({"max_price": 400000}).matches(flat)
    assert SearchCriteria({"max_price": 400000}).matches(flat, skip="price")
    assert not SearchCriteria({"min_lease_years": 61}).matches(flat)


def test_loader_window_and_stats():
    rows = [{**ROW, "month": f"2024-{m:02d}", "resale_price": str(400000 + m * 1000)} for m in range(1, 13)]
    rows += [ROW, {**ROW, "month": "2025-12"}, {**ROW, "resale_price": "bad"}]   # 2 recent + 1 malformed
    dataset, warning = CsvTransactionLoader(write_csv(rows)).load()
    assert warning == "Skipped 1 malformed rows."
    recent = dataset.recent(12)
    assert recent.month_range() == ("2025-01", "2025-12")
    result = StatsCalculator().compute(recent.filter(SearchCriteria({"towns": ["BEDOK"]})))
    assert result.count == 2
    assert result.to_dict()["price"]["median"] == 450000


def test_missing_file_gives_warning_not_crash():
    dataset, warning = CsvTransactionLoader("/no/such/file.csv").load()
    assert dataset.is_empty() and warning.startswith("Data file not found")


def test_relaxation_report():
    dataset, _ = CsvTransactionLoader(write_csv([ROW, ROW])).load()
    criteria = SearchCriteria({"towns": ["BEDOK"], "max_price": 100000, "firm": ["town"]})
    report = RelaxationAnalyser(dataset, StatsCalculator()).report(criteria, ["town", "price"])
    assert [(r["criterion"], r["firm"], r["matches_if_relaxed"]) for r in report] == [
        ("town", True, 0), ("price", False, 2)]


def test_result_store_crud():
    path = os.path.join(tempfile.mkdtemp(), "results.json")
    store: ResultStore = JsonResultStore(path)
    assert store.load() == ""
    entry = {"query_id": "q1", "query": "x", "criteria": {"towns": ["BEDOK"]}, "result": {"label": "Achievable"}}
    assert store.save(entry) is None
    assert store.save(dict(entry)) is None and len(store.get_all()) == 1, "same id replaces"
    assert len(store.find(town="bedok", label="achiev")) == 1
    assert store.find(town="PUNGGOL") == []
    assert store.update_note("q1", " call agent ") is None
    reloaded = JsonResultStore(path)
    reloaded.load()
    assert reloaded.get_all()[0]["note"] == "call agent"
    assert reloaded.delete("missing") is not None
    assert reloaded.delete("q1") is None and reloaded.get_all() == []


def test_corrupt_json_is_set_aside():
    path = os.path.join(tempfile.mkdtemp(), "ai_cache.json")
    with open(path, "w", encoding="utf-8") as file:
        file.write("{not json")
    cache, warning = JsonCacheStore(path).load()
    assert cache == {} and "set aside" in warning
    assert os.path.exists(path + ".corrupt")


def test_query_id_ignores_case_and_spacing():
    assert ResultStore.make_query_id("4 Room  Bedok") == ResultStore.make_query_id("4 room bedok")
