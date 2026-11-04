# HDB advisor main application implementation plan

Create `main.py` as the command line entry point for the existing four managers,
following the supplied old main program. It will coordinate calls and pass data
between managers. The application runs entirely in the terminal, including in Docker.

## Manager responsibilities

| Manager | Responsibilities used by main |
| --- | --- |
| `io_manager` | Read menu choices and queries, confirm criteria, display warnings, assessments and past searches. All terminal input and output goes through this manager. |
| `ai_manager` | Parse queries and explain computed results. It owns Gemini calls, response validation, retries and updates to the shared cache dictionary. |
| `data_manager` | Load transactions, select recent records, build vocabulary, filter sales, compute statistics and relaxation reports, and read or save JSON files. |
| `logic_manager` | Validate search criteria, decide whether relaxation is needed, list active criteria, and determine the final assessment, confidence and caveats. |

## Startup and configuration

1. Resolve paths relative to `main.py`. Use `HDB_DATA_DIR` when supplied;
   otherwise use the project `data` directory. Use `HDB_DATA_PATH` when supplied;
   otherwise read `resale_flat_prices.csv` from the data directory.
2. Configure file logging at `data/app.log` (or the configured data directory).
   If logging cannot be opened, discard log messages so logger output does not
   bypass `io_manager`.
3. Call `data_manager.load_transactions(DATA_PATH)`. Display any warning through
   `io_manager`; if there are no usable transactions, display the error and stop.
4. Call `recent_records(records, 12)` and `month_range(recent)`. The window is
   the latest 12 calendar months in the dataset, relative to its latest sale month.
5. Build vocabulary from all loaded records with `get_vocabulary(records)`.
   Load the AI cache and past results with `load_cache` and `load_results`.
   Missing JSON files start empty; other load warnings are displayed.
6. Call `show_welcome(window, len(recent))` so the displayed transaction count
   agrees with the displayed search period.

## Menu flow

Repeat `io_manager.get_menu_choice()` until the buyer quits.

- **New search:** prompt for a query and run the search flow below. A retry asks
  for a new query. `prompt_query()` returning `None` cancels back to the menu.
- **View past searches:** call `prompt_past_filter()`, pass its town, flat type
  and label filters to `data_manager.query_results()`, and display the returned
  entries with `show_past_results()`. Then return to the menu.
- **Quit:** display `Goodbye.` and return. The I/O manager also maps end of input
  or Ctrl+C at the menu to this choice.

## Flow for one search

```text
io_manager.prompt_query
  -> ai_manager.parse_query
  -> logic_manager.validate_criteria
  -> io_manager.confirm_criteria
  -> data_manager.filter_transactions and compute_stats
  -> logic_manager.needs_relaxation
       -> if needed: logic_manager.active_criteria
                     -> data_manager.relaxation_report
  -> ai_manager.analyse_results
  -> logic_manager.assess_result
  -> io_manager.show_result
  -> data_manager.make_query_id and upsert_result
  -> data_manager.save_results and save_cache
  -> main menu
```

1. Parse the query using the dataset vocabulary and shared cache. A parsing
   failure displays an error and returns `("retry", results)` without saving a
   search result.
2. Validate the parsed criteria with the logic manager. Display each validation
   note. If no usable criterion remains, display the problem and return a retry.
   Otherwise show the cleaned criteria and ask the buyer to confirm. Declining
   confirmation also returns a retry before filtering or analysis.
3. Filter the recent transactions using the confirmed criteria and compute
   their statistics. Let `logic_manager.needs_relaxation(stats["count"])` decide
   whether to request a relaxation report. Its current threshold is fewer than
   five matching sales. The report drops each active criterion separately,
   retains its firm status, and leaves the confirmed search criteria intact.
4. Request AI analysis using only the cleaned criteria, computed statistics and
   relaxation report. If analysis fails, show a warning and pass `None` to the
   logic manager, which handles missing AI analysis and retains available figures.
5. Call `assess_result` to apply the existing label, confidence, price display,
   lease advisory and budget shortfall rules. Display the result with its window.
6. Build an entry containing `query_id`, `query`, `criteria` and `result`.
   `make_query_id` ignores case and repeated spaces; `upsert_result` replaces an
   existing entry for the same query instead of duplicating it.
7. Save results to `results.json` and the cache to `ai_cache.json`. Display any
   save warnings, keep the updated results in memory, and return
   `("done", updated_results)` to the menu loop.

## Implementation and verification

Use plain functions and standard library imports in `main.py`, with a guarded
`main()` call so imports do not start the menu. Keep `setup_logging()` and
`run_search()` separate from the menu function, matching the old entry point.
Document command line setup and the test command in the README.

Verify the integrated flow with temporary CSV and JSON files, simulated buyer
input, and stubbed AI transport. Cover successful search and persistence,
repeated query replacement, recent window selection, thin or empty matches,
AI analysis failure, parse and validation retries, declined confirmation,
cancellation, past search filtering, startup errors and save warnings. Run the
existing manager checks as well. No live Gemini request is needed for these tests.

For live searches, provide a resale CSV with the columns required by
`data_manager.REQUIRED_COLUMNS`, install `google-genai`, and configure
`GEMINI_API_KEY`. `GEMINI_MODEL` can override the model selected by `ai_manager`.
