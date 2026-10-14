"""Command line entry point for the AI HDB Resale Price Advisor.

Search flow: io_manager -> ai_manager -> logic_manager -> io_manager
-> data_manager -> ai_manager -> logic_manager -> io_manager -> data_manager.
This module coordinates the managers; each manager owns its input, processing
or persistence. See IMPLEMENTATION_PLAN.md for the full application flow.
"""

import logging
import os

import ai_manager
import data_manager
import io_manager
import logic_manager


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.environ.get("HDB_DATA_DIR", os.path.join(BASE_DIR, "data"))
DATA_PATH = os.environ.get("HDB_DATA_PATH", os.path.join(DATA_DIR, "resale_flat_prices.csv"))
RESULTS_PATH = os.path.join(DATA_DIR, "results.json")
CACHE_PATH = os.path.join(DATA_DIR, "ai_cache.json")
LOG_PATH = os.path.join(DATA_DIR, "app.log")
RECENT_MONTHS = 12


def setup_logging():
    """Keep log messages off the terminal, including when the log is unwritable."""
    try:
        os.makedirs(DATA_DIR, exist_ok=True)
        logging.basicConfig(
            filename=LOG_PATH,
            level=logging.INFO,
            format="%(asctime)s %(name)s %(levelname)s %(message)s",
        )
    except OSError:
        logging.basicConfig(handlers=[logging.NullHandler()])


def run_search(query: str, recent: list[dict], vocabulary: dict, cache: dict,
               results: list[dict], window: tuple[str, str]):
    """Run one confirmed search; return a retry or the updated saved results."""
    # AI Manager prompts AI API to parse user query into raw_criteria
    with io_manager.ai_progress() as on_attempt:
        raw_criteria, error = ai_manager.parse_query(
            query, vocabulary, cache, on_attempt=on_attempt
        )
    # If theres an issue, return the retry status and get user to prompt again
    if error:
        io_manager.show_error(
            f"Could not understand the request right now ({error}). Please try again."
        )
        return "retry", results


    # logic mangager checks if parsed AI data matches dataset entries and marks unknown values as unresolved
    criteria, notes, problem = logic_manager.validate_criteria(raw_criteria, vocabulary)
    for note in notes:
        io_manager.show_warning(note)
    if problem:
        io_manager.show_error(
            problem + " Please mention at least a town, flat type, storey, size, lease or price."
        )
        return "retry", results
    if not io_manager.confirm_criteria(criteria):
        return "retry", results

    matches = data_manager.filter_transactions(recent, criteria)
    stats = data_manager.compute_stats(matches)
    relaxation = []
    if logic_manager.needs_relaxation(stats["count"]):
        relaxation = data_manager.relaxation_report(
            recent, criteria, logic_manager.active_criteria(criteria)
        )

    with io_manager.ai_progress() as on_attempt:
        analysis, ai_error = ai_manager.analyse_results(
            criteria, stats, relaxation, cache, on_attempt=on_attempt
        )
    if ai_error:
        io_manager.show_warning(
            f"AI analysis unavailable ({ai_error}). Showing the search figures only."
        )
    result = logic_manager.assess_result(criteria, stats, relaxation, analysis)
    
    # Store results with data manager
    entry = {
        "query_id": data_manager.make_query_id(query),
        "query": query,
        "criteria": criteria,
        "result": result,
    }
    results = data_manager.upsert_result(results, entry)
    for message in (
        data_manager.save_results(RESULTS_PATH, results),
        data_manager.save_cache(CACHE_PATH, cache),
    ):
        if message:
            io_manager.show_warning(message)

    # Display final results to user
    io_manager.show_result(result, window)


    return "done", results


def main():
    """Load search data, then handle new searches, saved searches and quitting."""
    setup_logging()
    records, warning = data_manager.load_transactions(DATA_PATH)
    if not records:
        io_manager.show_error(warning)
        return
    if warning:
        io_manager.show_warning(warning)

    recent = data_manager.recent_records(records, RECENT_MONTHS)
    window = data_manager.month_range(recent)
    vocabulary = data_manager.get_vocabulary(records)
    cache, cache_warning = data_manager.load_cache(CACHE_PATH)
    results, results_warning = data_manager.load_results(RESULTS_PATH)
    for message in (cache_warning, results_warning):
        if message:
            io_manager.show_warning(message)

    io_manager.show_welcome(window, len(recent))
    while True:
        choice = io_manager.get_menu_choice()
        if choice == "3":
            io_manager.show_message("Goodbye.")
            return
        if choice == "2":
            wanted = io_manager.prompt_past_filter()
            io_manager.show_past_results(data_manager.query_results(results, **wanted))
            continue

        status = "retry"
        while status == "retry":
            query = io_manager.prompt_query()
            if query is None:
                break
            status, results = run_search(query, recent, vocabulary, cache, results, window)


if __name__ == "__main__":
    main()
