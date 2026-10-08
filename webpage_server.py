"""Serve the landing page and its static files."""

from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parent


landing_page_handler = partial(SimpleHTTPRequestHandler, directory=str(PROJECT_ROOT))


def serve_webpage(host="127.0.0.1", port=8000):
    """Start the local web server until interrupted."""
    server = ThreadingHTTPServer((host, port), landing_page_handler)
    browser_host = "127.0.0.1" if host == "0.0.0.0" else host
    print(f"Landing page: http://{browser_host}:{server.server_port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping server.")
    finally:
        server.server_close()
