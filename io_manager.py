"""I/O Manager: every boundary between the program and the user.

Layer 1 of the pipeline. All print() and input() calls in the project live here.
It formats results but never decides anything about them.
"""

import contextlib
import sys
import threading


MIN_QUERY_LENGTH = 40 #minimum length of query
LINE = "-" * 64
DISCLAIMER = ("These are completed sales (indicative only), not current listings. "
              "This is a reference for setting expectations, not a valuation or financial advice.")


@contextlib.contextmanager
def ai_progress(interval=0.4):
    """Yield an attempt callback and animate until the AI operation finishes.

    Start on the first real attempt so cached responses need no loading line.
    Redirected output gets one plain line per attempt instead of animation.
    """
    stream = sys.stdout
    animated = stream.isatty()
    stop = threading.Event()
    lock = threading.Lock()
    state = {"label": "", "dots": 1, "width": 0}
    worker = None

    def render():
        text = state["label"] + "." * state["dots"]
        state["width"] = max(state["width"], len(text))
        print("\r" + text.ljust(state["width"]), end="", flush=True, file=stream)

    def animate():
        while not stop.wait(interval):
            with lock:
                state["dots"] = state["dots"] % 3 + 1
                render()

    def show_attempt(attempt):
        nonlocal worker
        label = "Loading" if attempt == 1 else f"Retrying({attempt - 1})"
        if not animated:
            print(label + "...", flush=True, file=stream)
            return
        with lock:
            state["label"] = label
            state["dots"] = 1
            render()
        if worker is None:
            worker = threading.Thread(target=animate, name="ai-progress", daemon=True)
            worker.start()

    try:
        yield show_attempt
    finally:
        stop.set()
        if worker is not None:
            worker.join()
            print("\r" + " " * state["width"] + "\r", end="", flush=True, file=stream)


def read_line(prompt): #shows prompt and returns what the user typed
    #Read one line of input; returns None on Ctrl+C or end of input so it does not crash.
    try:
        return input(prompt)
    except (EOFError, KeyboardInterrupt): #prevents this code from crashing by running in backup
        print()
        return None

def show_message(text):
    #Print a plain message.
    print(text)

def show_warning(text):
    #Print a warning that does not stop the program.
    print(f"[!] {text}")

def show_error(text):
    #Print error message
    print(f"[x] {text}")

def format_money(value):
    #Format number in Singapore dollars, e.g. $350,000
    #condition to check the value
    if value is None:
        return "n/a"    
    else:
        return f"${value:,.0f}" #0 decimal


def show_welcome(window, record_count):
    #Print the title
    print(LINE) #formatting, constant from the start of code
    print("AI HDB Resale Price Advisor")
    print(f"Based on {record_count:,} resale transactions from {window[0]} to {window[1]}.")
    print(DISCLAIMER)#constant from the start of code
    print(LINE)

def get_menu_choice():
    #Show the main menu and return '1', '2' or '3' (quit on end of input)
    while True:
        print("\n1. New search\n2. View past searches\n3. Quit")
        choice = read_line("Choose 1-3: ")
        if choice is None: 
            return "3"
        choice = choice.strip() #remove spaces before and after
        if choice == "": #empty input
            show_warning("No option entered. Please type 1, 2 or 3.")
            continue #go back to the top of the loop and ask again
        if choice in ("1", "2", "3"):
            return choice
        show_error("Please enter 1, 2 or 3.") #if it is not "1","2" or "3"


def prompt_query():
    #Ask for the buyer's request; reject short input and re-prompt. None means cancelled.
    print("\nDescribe what you are looking for in your own words. Helpful details: town, flat type,")
    print("storey, floor area (sqm), minimum remaining lease and price. Type 'back' to cancel.")
    while True:
        text = read_line("> ") #shows > and waits for buyer input
        if text is None or text.strip().lower() in ("back", "q"): #This checks whether the buyer wants to cancel.
            return None
        text = " ".join(text.split()) #drops all extra spaces
        if len(text) >= MIN_QUERY_LENGTH: #checks whether characters is above the minimum
            return text
        show_error(f"Please give more detail ({len(text)}/{MIN_QUERY_LENGTH} characters).")

def format_criteria_lines(criteria): #takes the criteria dictionary from the AI Manager
    #Describe the parsed criteria as readable lines, marking firm requirements.
    firm = criteria.get("firm", []) # .get() returns an empty list if "firm" is missing, instead of crashing.
    tag = lambda name: " (firm)" if name in firm else " (preference)" #lambda is a one-line function
    lines = [] #eah readable line gets added here
    # Town: only shown if the AI found at least one town
    # ", ".join turns ["ANG MO KIO", "BISHAN"] into "ANG MO KIO, BISHAN"
    if criteria.get("towns"):
        lines.append("Town: " + ", ".join(criteria["towns"]) + tag("town"))

    #same as towns
    if criteria.get("flat_types"):
        lines.append("Flat type: " + ", ".join(criteria["flat_types"]) + tag("flat_type"))


    # Storey range: shown if either end was given; a missing end shows as "any"
    # "is not None" is used so a value of 0 isn't skipped
    # :g removes unnecessary decimals, e.g. 7.0 -> 7
    if criteria.get("min_storey") is not None or criteria.get("max_storey") is not None:
        low, high = criteria.get("min_storey"), criteria.get("max_storey")
        lines.append(f"Storey: {'any' if low is None else f'{low:g}'} to {'any' if high is None else f'{high:g}'}" + tag("storey"))

    #works the same way as storey
    if criteria.get("min_area") is not None or criteria.get("max_area") is not None:
        low, high = criteria.get("min_area"), criteria.get("max_area")
        lines.append(f"Floor area (sqm): {'any' if low is None else f'{low:g}'} to {'any' if high is None else f'{high:g}'}" + tag("floor_area"))

     # Remaining lease: minimum only, since buyers want at least X years left
    if criteria.get("min_lease_years") is not None:
        lines.append(f"Remaining lease: at least {criteria['min_lease_years']:g} years" + tag("lease"))

     # Price range: uses format_money so numbers show as $260,000; a missing end shows as "any"
    if criteria.get("min_price") is not None or criteria.get("max_price") is not None:
        lines.append(f"Price: {format_money(criteria.get('min_price')) if criteria.get('min_price') is not None else 'any'}"
                     f" to {format_money(criteria.get('max_price')) if criteria.get('max_price') is not None else 'any'}" + tag("price"))

    # Return the finished lines; confirm_criteria() prints them for the buyer
    return lines


def confirm_criteria(criteria):
    #Echo the parsed criteria and ask the buyer to confirm before searching.
    print("\nI understood your request as:")

    for line in format_criteria_lines(criteria):
        print("  - " + line)

    # If the AI couldn't understand part of the request, show it so the buyer knows it was ignored
    # "; ".join turns ["near MRT", "quiet area"] into "near MRT; quiet area"
    if criteria.get("unresolved"):
        print("  Not understood: " + "; ".join(criteria["unresolved"]))

    # Keep asking until the buyer gives a clear yes or no
    while True:
        answer = read_line("Search with these criteria? [y/n]: ")

        # No, or Ctrl+C / end of input: cancel the search (None is checked first so .strip() can't crash)
        # .strip().lower() lets "  N", "NO" and "no" all count
        if answer is None or answer.strip().lower() in ("n", "no"):
            return False

        # Yes: go ahead with the search
        if answer.strip().lower() in ("y", "yes"):
            return True

        #Invalid Input
        show_error("Please answer y or n.")


def show_result(result, window):
    #Print the full assessment for one search.
    print("\n" + LINE)
    print(f"Outcome: {result['label']}   (confidence {result['confidence']:.2f})")
    print(f"Flats matched: {result['match_count']} sales, {window[0]} to {window[1]}")
    print(LINE)

    #Price Range
    price = result["price_range"]
    if price:
        # p25 to p75 is the middle half of prices, so very cheap or expensive outliers are left out
        print(f"Price range: {format_money(price['p25'])} to {format_money(price['p75'])} "
              f"(middle half), median {format_money(price['median'])}")

        # Lowest to highest sale, plus price per square metre for comparing different flat sizes
        print(f"Full range: {format_money(price['min'])} to {format_money(price['max'])}; "
              f"per sqm {format_money(price['per_sqm_p25'])} to {format_money(price['per_sqm_p75'])}")
    elif result["match_count"] > 0:
        #too few to trust a price range, so it's hidden
        print("Price range withheld: too few matching sales to be a reliable benchmark.")
    profile = result["profile"]

    #Profile: typical matching flat look
    if profile:
        print(f"\nTypical flat: {profile['common_flat_type']} {profile['common_flat_model']} in {profile['common_town']}, "
              f"{profile['median_floor_area_sqm']:g} sqm, {profile['median_lease_years']:g} years lease left, "
              f"storey {profile['typical_storey_band']}")
        sale = profile["representative"]
        print(f"Representative sale: Blk {sale['block']} {sale['street_name']}, {sale['storey_range']}, "
              f"{sale['floor_area_sqm']:g} sqm, {sale['remaining_lease']}, "
              f"{format_money(sale['resale_price'])} ({sale['month']})")
        #this prints if the AI gives a summary
        if profile["summary"]:
            print(profile["summary"])
    binding = result["binding_constraint"]

    #Binding Constraint: the requirement limiting results most
    if binding:
        print(f"\nLimiting requirement: {binding['criterion']}")
        print(binding["explanation"])
        #How many matches there would be if only this requirement were dropped.
        if binding["matches_if_relaxed"] is not None:
            print(f"Dropping it alone would give {binding['matches_if_relaxed']} matching sales.")

    #unrealistic budget
    if result["shortfall"]:
        print(f"Budget shortfall: about {format_money(result['shortfall'])} below typical prices for the rest of your criteria.")

    # For each requirement: how many sales would match if that one alone were dropped
    if result["relaxation_triggered"] and result["relaxation"]:
        print("\nMatches if each requirement were dropped on its own:")
        for item in result["relaxation"]:
            print(f"  - {item['criterion']}: {item['matches_if_relaxed']}")

    # Pros and trade-offs
    # Loops twice: first prints "Pros" from result["pros"], then "Trade-offs" from result["cons"]
    # Each point is shown with the figure that supports it in [brackets]
    for heading, key in (("Pros", "pros"), ("Trade-offs", "cons")):
        if result[key]:
            print(f"\n{heading}:")
            for item in result[key]:
                print(f"  - {item['point']} [{item['figure']}]")

    #AI's explanation of how it weighed the trade-offs
    if result["reasoning"]:
        print("\n" + result["reasoning"])

    # Notes: flags (e.g. lease advisory) and caveats (e.g. low confidence)
    # + joins the two lists so both are printed in one loop
    for text in result["flags"] + result["caveats"]:
        print(f"\nNote: {text}")

    #Disclaimer is always shown last
    print("\n" + DISCLAIMER)

def prompt_past_filter():
    #Ask which past searches to show. Blank answers mean 'any'.

    # Ask three optional filter questions; pressing Enter skips a filter
    # "or ''" turns None (Ctrl+C / end of input) into an empty string,
    # so .strip() below can't crash on None
    town = read_line("Filter by town (Enter for any): ") or ""
    flat_type = read_line("Filter by flat type, e.g. 4 ROOM (Enter for any): ") or ""

    # Return the filters as a dictionary for data_manager to search saved results
    # .strip() removes extra spaces; an empty string "" means "don't filter on this"
    # e.g. {"town": "PUNGGOL", "flat_type": "", "label": ""} -> any Punggol search
    return {"town": town.strip(), "flat_type": flat_type.strip()}

def summarise_criteria(criteria: dict) -> str:
    """One-line summary of the parsed criteria, for the past-searches list."""
    parts = []
    if criteria.get("towns"):
        parts.append(", ".join(criteria["towns"]))
    if criteria.get("flat_types"):
        parts.append(", ".join(criteria["flat_types"]))
    if criteria.get("min_storey") is not None or criteria.get("max_storey") is not None:
        low, high = criteria.get("min_storey"), criteria.get("max_storey")
        parts.append(f"storey {'any' if low is None else f'{low:g}'}-{'any' if high is None else f'{high:g}'}")
    if criteria.get("min_area") is not None:
        parts.append(f"min {criteria['min_area']:g} sqm")
    if criteria.get("min_lease_years") is not None:
        parts.append(f"lease {criteria['min_lease_years']:g}+ yrs")
    if criteria.get("min_price") is not None or criteria.get("max_price") is not None:
        low, high = criteria.get("min_price"), criteria.get("max_price")
        parts.append(f"{format_money(low) if low is not None else 'any'} to {format_money(high) if high is not None else 'any'}")
    return " | ".join(parts)

def show_past_results(entries):
    #List saved searches, one block each.
    # No matching searches: tell the user and stop here
    # "not entries" is True when the list is empty
    if not entries:
        print("No saved searches match.")
        return

    # enumerate gives a number with each entry; start=1 numbers them 1, 2, 3... instead of 0, 1, 2...
    for number, entry in enumerate(entries, start=1):
        result = entry["result"]
        # Use the median price if a price range was saved; otherwise None
        # (e.g. thin-evidence searches have no price range), which format_money shows as "n/a"
        median = result["price_range"]["median"] if result.get("price_range") else None
        
        # Line 1: the search number and the buyer's query
        # [:90] cuts long queries to the first 90 characters so each entry fits on one line
        heading = summarise_criteria(entry.get("criteria", {})) or entry["query"][:90]
        print(f"\n{number}. {heading}")

        # Line 2: outcome, number of matches, median price and confidence (2 decimal places)
        print(f"   {result['label']} | {result['match_count']} matches | median {format_money(median)} "
              f"| confidence {result['confidence']:.2f}")
