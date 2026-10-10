"""Application entry point for the landing page."""

import os

from webpage_server import serve_webpage


if __name__ == "__main__":
    serve_webpage(host=os.environ.get("HOST", "127.0.0.1"))
