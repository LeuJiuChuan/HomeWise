import argparse

from cli_app import CliApp
from web_app import WebApp


def main():
    parser = argparse.ArgumentParser(description="HomeWise HDB resale price advisor")
    parser.add_argument("command", choices=["cli", "web"], help="how to run the app")
    command = parser.parse_args().command
    (CliApp() if command == "cli" else WebApp()).launch()


if __name__ == "__main__":
    main()
