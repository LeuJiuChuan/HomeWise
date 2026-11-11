"""ProgressIndicator: animated 'Loading...' / 'Retrying(1)...' line, run on a background thread."""

import sys
import threading
from typing import Optional


class ProgressIndicator:
    """Animated 'Loading...' / 'Retrying(1)...' line while the AI works.

    Starts on the first real attempt so cached responses need no loading line.
    Redirected output gets one plain line per attempt instead of animation.
    """

    def __init__(self, stream=None, interval: float = 0.4):
        self._stream = stream or sys.stdout
        self._interval = interval
        self._animated = self._stream.isatty()
        self._stop = threading.Event()
        self._lock = threading.Lock()
        self._label = ""
        self._dots = 1
        self._width = 0
        self._worker: Optional[threading.Thread] = None

    def _render(self):
        text = self._label + "." * self._dots
        self._width = max(self._width, len(text))
        print("\r" + text.ljust(self._width), end="", flush=True, file=self._stream)

    def _animate(self):
        while not self._stop.wait(self._interval):
            with self._lock:
                self._dots = self._dots % 3 + 1
                self._render()

    def show_attempt(self, attempt: int):
        """Called by the AI manager before each attempt (1 = first try)."""
        label = "Loading" if attempt == 1 else f"Retrying({attempt - 1})"
        if not self._animated:
            print(label + "...", flush=True, file=self._stream)
            return
        with self._lock:
            self._label = label
            self._dots = 1
            self._render()
        if self._worker is None:
            self._worker = threading.Thread(target=self._animate, name="ai-progress", daemon=True)
            self._worker.start()

    def finish(self):
        """Stop the thread and clear the line."""
        self._stop.set()
        if self._worker is not None:
            self._worker.join()
            print("\r" + " " * self._width + "\r", end="", flush=True, file=self._stream)
