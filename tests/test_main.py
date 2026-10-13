"""Command line integration checks. Run with python -m tests.test_main."""

import contextlib
import csv
import io
import json
import logging
import os
import tempfile
from unittest.mock import patch

import ai_manager
import data_manager
import logic_manager
import main as advisor


QUERY = "I want a 4 room flat in Punggol below 600k with a long lease"


def criteria(**overrides):
    values = {
        "towns": ["PUNGGOL"], "flat_types": ["4 ROOM"],
        "min_storey": None, "max_storey": None,
        "min_area": None, "max_area": None, "min_lease_years": None,
        "min_price": None, "max_price": 600000,
        "firm": ["price"], "unresolved": [],
    }
    values.update(overrides)
    return values


def analysis(binding="none"):
    return {
        "binding_constraint": {"criterion": binding, "explanation": "Based on matching sales."},
        "profile_summary": "Typical matching 4 room flats.",
        "pros": [{"point": "Matching sales available", "figure": "20 sales"}],
        "cons": [], "confidence": 0.9, "reasoning": "Based on completed transactions.",
    }


def transaction(month="2026-09", price=500000):
    return {
        "month": month, "town": "PUNGGOL", "flat_type": "4 ROOM",
        "block": "123", "street_name": "PUNGGOL FIELD", "storey_range": "07 TO 09",
        "floor_area_sqm": "90", "flat_model": "Model A", "lease_commence_date": "2010",
        "remaining_lease": "80 years 03 months", "resale_price": str(price),
    }


@contextlib.contextmanager
def session(rows, inputs, replies=()):
    """Isolate files and input; replace only the AI network transport."""
    with tempfile.TemporaryDirectory() as folder, contextlib.ExitStack() as stack:
        paths = {
            "DATA_DIR": folder, "DATA_PATH": os.path.join(folder, "resale_flat_prices.csv"),
            "RESULTS_PATH": os.path.join(folder, "results.json"),
            "CACHE_PATH": os.path.join(folder, "ai_cache.json"),
            "LOG_PATH": os.path.join(folder, "app.log"),
        }
        with open(paths["DATA_PATH"], "w", encoding="utf-8", newline="") as file:
            writer = csv.DictWriter(file, fieldnames=data_manager.REQUIRED_COLUMNS)
            writer.writeheader()
            writer.writerows(rows)
        stack.enter_context(patch.multiple(advisor, **paths))
        stack.enter_context(patch.object(advisor, "setup_logging"))
        stack.enter_context(patch("builtins.input", side_effect=inputs))
        transport = stack.enter_context(patch.object(ai_manager, "call_gemini", side_effect=replies))
        stack.enter_context(patch.object(ai_manager.time, "sleep"))
        output = stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
        yield paths, output, transport


def reply(payload):
    return json.dumps(payload), None


def read_json(path):
    with open(path, encoding="utf-8") as file:
        return json.load(file)


def test_search_history_and_cache_survive_restart():
    rows = [transaction()] * 19 + [transaction("2025-10"), transaction("2025-09")]
    inputs = ["1", QUERY, "y", "2", "punggol", "4 room", "Achievable", "3"]
    with session(rows, inputs, [reply(criteria()), reply(analysis())]) as (paths, output, transport):
        advisor.main()
        entries = read_json(paths["RESULTS_PATH"])
        assert len(entries) == 1
        assert entries[0]["result"]["label"] == logic_manager.LABEL_ACHIEVABLE
        assert entries[0]["result"]["match_count"] == 20
        assert "20 resale transactions from 2025-10 to 2026-09" in output.getvalue()
        assert "Achievable | 20 matches" in output.getvalue()
        assert len(read_json(paths["CACHE_PATH"])) == 2
        assert transport.call_count == 2

        # The second session loads persisted responses and replaces the same query.
        with patch("builtins.input", side_effect=["1", QUERY.upper(), "y", "1", QUERY, "y", "3"]):
            transport.side_effect = [reply(criteria())]  # uppercase query has a different parse prompt
            advisor.main()
        assert transport.call_count == 3
        assert len(read_json(paths["RESULTS_PATH"])) == 1


def test_budget_relaxation_uses_real_counts():
    rows = [transaction()] * 20
    with session(rows, ["1", QUERY, "y", "3"],
                 [reply(criteria(max_price=400000)), reply(analysis("price"))]) as (paths, output, _):
        advisor.main()
        result = read_json(paths["RESULTS_PATH"])[0]["result"]
        assert result["label"] == logic_manager.LABEL_BUDGET
        assert result["match_count"] == 0
        assert result["binding_constraint"]["matches_if_relaxed"] == 20
        assert result["shortfall"] == 100000
        assert result["price_range"] is None
        assert "Budget shortfall: about $100,000" in output.getvalue()


def test_thin_evidence_withholds_prices():
    with session([transaction()] * 3, ["1", QUERY, "y", "3"],
                 [reply(criteria()), reply(analysis("town"))]) as (paths, output, _):
        advisor.main()
        result = read_json(paths["RESULTS_PATH"])[0]["result"]
        assert result["label"] == logic_manager.LABEL_INSUFFICIENT
        assert result["relaxation_triggered"] is True
        assert result["price_range"] is None
        assert "Price range withheld" in output.getvalue()


def test_analysis_failure_still_displays_and_saves_figures():
    replies = [reply(criteria())] + [(None, "simulated API failure")] * ai_manager.MAX_ATTEMPTS
    with session([transaction()] * 20, ["1", QUERY, "y", "3"], replies) as (paths, output, _):
        with patch.object(ai_manager.logger, "warning"):
            advisor.main()
        result = read_json(paths["RESULTS_PATH"])[0]["result"]
        assert result["label"] == logic_manager.LABEL_LOW_CONFIDENCE
        assert result["price_range"]["median"] == 500000
        assert result["pros"] == []
        assert "AI analysis unavailable" in output.getvalue()
        assert "Price range: $500,000" in output.getvalue()


def test_parse_failure_retries_then_cancels_without_saving():
    replies = [(None, "simulated parse failure")] * ai_manager.MAX_ATTEMPTS
    with session([transaction()], ["1", QUERY, "back", "3"], replies) as (paths, output, _):
        with patch.object(ai_manager.logger, "warning"):
            advisor.main()
        assert "Could not understand the request" in output.getvalue()
        assert not os.path.exists(paths["RESULTS_PATH"])
        assert "Goodbye." in output.getvalue()


def test_invalid_criteria_retries_with_validation_warning():
    invalid = criteria(towns=["UNKNOWN"], flat_types=[], max_price=None)
    with session([transaction()], ["1", QUERY, "back", "3"], [reply(invalid)]) as (paths, output, _):
        advisor.main()
        assert "Ignored unknown town" in output.getvalue()
        assert "No usable search criteria" in output.getvalue()
        assert not os.path.exists(paths["RESULTS_PATH"])


def test_declined_confirmation_and_cancellation_skip_analysis():
    with session([transaction()], ["1", QUERY, "n", "back", "1", "back", "3"],
                 [reply(criteria())]) as (paths, output, transport):
        advisor.main()
        assert transport.call_count == 1
        assert not os.path.exists(paths["RESULTS_PATH"])
        assert "Goodbye." in output.getvalue()


def test_startup_missing_csv_stops_before_menu():
    with session([], []) as (paths, output, transport):
        os.remove(paths["DATA_PATH"])
        advisor.main()
        assert "Data file not found" in output.getvalue()
        assert "New search" not in output.getvalue()
        assert transport.call_count == 0


def test_startup_empty_csv_stops_before_menu():
    with session([], []) as (_, output, _):
        advisor.main()
        assert "Data file contains no usable rows" in output.getvalue()
        assert "New search" not in output.getvalue()


def test_startup_load_warnings_and_eof_quit():
    rows = [transaction(), transaction(price="invalid")]
    with session(rows, [EOFError]) as (paths, output, _):
        with open(paths["CACHE_PATH"], "w", encoding="utf-8") as file:
            file.write("invalid JSON")
        with open(paths["RESULTS_PATH"], "w", encoding="utf-8") as file:
            json.dump({}, file)
        advisor.main()
        assert "Skipped 1 malformed rows" in output.getvalue()
        assert "ai_cache.json was unreadable" in output.getvalue()
        assert "results.json had an unexpected format" in output.getvalue()
        assert os.path.exists(paths["CACHE_PATH"] + ".corrupt")
        assert "Goodbye." in output.getvalue()


def test_save_failures_keep_search_available_in_memory():
    inputs = ["1", QUERY, "y", "2", "", "", "", "3"]
    with session([transaction()] * 20, inputs, [reply(criteria()), reply(analysis())]) as (paths, output, _):
        # Direct both writes at existing directories to exercise actual save errors.
        blocked_path = os.path.join(paths["DATA_DIR"], "blocked")
        os.mkdir(blocked_path)
        with patch.multiple(advisor, RESULTS_PATH=blocked_path, CACHE_PATH=blocked_path):
            advisor.main()
        assert output.getvalue().count("Could not save") == 2
        assert "Achievable | 20 matches" in output.getvalue()


def test_logging_failure_uses_null_handler():
    # Run the real logging setup in isolation from the integration session fixture.
    with patch.object(advisor.os, "makedirs", side_effect=OSError("unwritable")), \
            patch.object(logging, "basicConfig") as configure:
        advisor.setup_logging()
    handler = configure.call_args.kwargs["handlers"][0]
    assert isinstance(handler, logging.NullHandler)


if __name__ == "__main__":
    checks = [value for name, value in list(globals().items()) if name.startswith("test_")]
    for check in checks:
        check()
        print("PASS", check.__name__)
    print(f"{len(checks)} integration checks passed")
