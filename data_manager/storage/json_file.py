import json
import os
from typing import Optional


class JsonFile:
    """One JSON file on disk: safe reading and atomic writing."""

    def __init__(self, path: str):
        self._path = path

    @property
    def name(self) -> str:
        return os.path.basename(self._path)

    def load(self, default):
        """Read the file. Missing gives (default, ''); corrupt is set aside, not fatal."""
        if not os.path.isfile(self._path):
            return default, ""
        try:
            with open(self._path, "r", encoding="utf-8") as file:
                data = json.load(file)
        except (OSError, json.JSONDecodeError, UnicodeDecodeError):
            backup = self._path + ".corrupt"
            try:
                os.replace(self._path, backup)
            except OSError:
                backup = "(could not back it up)"
            return default, f"{self.name} was unreadable and was set aside: {backup}"
        if not isinstance(data, type(default)):
            return default, f"{self.name} had an unexpected format and was ignored."
        return data, ""

    def save(self, data) -> Optional[str]:
        """Write atomically (temp file then rename). Returns an error message or None."""
        temp_path = self._path + ".tmp"
        try:
            os.makedirs(os.path.dirname(self._path) or ".", exist_ok=True)
            with open(temp_path, "w", encoding="utf-8") as file:
                json.dump(data, file, indent=2, sort_keys=True, ensure_ascii=False)
            os.replace(temp_path, self._path)
        except (OSError, TypeError) as error:
            return f"Could not save {self.name}: {error}"
        return None
