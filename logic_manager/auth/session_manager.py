import secrets
import threading
from typing import Optional


class SessionManager:
    """Signed-in web users. Logging in gives the browser a random token; the browser
    sends it with each request so the server knows whose searches to use.
    Tokens live in memory, so restarting the server signs everyone out."""

    def __init__(self):
        self._sessions: dict[str, str] = {}
        self._lock = threading.Lock()  # the web server handles requests on several threads

    def start(self, username: str) -> str:
        token = secrets.token_urlsafe(32)
        with self._lock:
            self._sessions[token] = username
        return token

    def user_for(self, token: str) -> Optional[str]:
        with self._lock:
            return self._sessions.get(token)

    def end(self, token: str) -> None:
        with self._lock:
            self._sessions.pop(token, None)
