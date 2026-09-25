"""Serve the landing page and its static files."""

from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parent


class LandingPageHandler(SimpleHTTPRequestHandler):
    """Load index.html and linked assets from the project folder."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(PROJECT_ROOT), **kwargs)


def serve_webpage(host="127.0.0.1", port=8000):
    """Start the local web server until interrupted."""
    server = ThreadingHTTPServer((host, port), LandingPageHandler)
    print(f"Landing page: http://{host}:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping server.")
    finally:
        server.server_close()
