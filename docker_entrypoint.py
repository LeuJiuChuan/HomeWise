"""Load the image's Gemini key before starting the container command."""

import os
import sys
from pathlib import Path


def load_api_key(path=Path("/app/.gemini_api_key")):
    """Use the baked-in key unless a runtime environment key was supplied."""
    if not os.environ.get("GEMINI_API_KEY") and path.is_file():
        os.environ["GEMINI_API_KEY"] = path.read_text(encoding="utf-8").strip()


if __name__ == "__main__":
    load_api_key()
    os.execvp(sys.argv[1], sys.argv[1:])
