"""I/O Manager: every boundary between the program and the user.

Layer 1 of the pipeline. All print() and input() calls in the project live here.
It formats results but never decides anything about them.
"""

MIN_QUERY_LENGTH = 40 #minimum length of query
LINE = "-" * 64
DISCLAIMER = ("These are completed sales (indicative only), not current listings. "
              "This is a reference for setting expectations, not a valuation or financial advice.")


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