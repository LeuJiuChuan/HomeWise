"""Check container credential loading without using a real API key."""

import os
import tempfile
from pathlib import Path
from unittest.mock import patch

from docker_entrypoint import load_api_key


def test_embedded_key_loaded():
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory, "key")
        path.write_text("test-key\n", encoding="utf-8")
        with patch.dict(os.environ, {}, clear=True):
            load_api_key(path)
            assert os.environ["GEMINI_API_KEY"] == "test-key"


def test_runtime_key_overrides_embedded_key():
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory, "key")
        path.write_text("embedded-test-key", encoding="utf-8")
        with patch.dict(os.environ, {"GEMINI_API_KEY": "runtime-test-key"}, clear=True):
            load_api_key(path)
            assert os.environ["GEMINI_API_KEY"] == "runtime-test-key"


def test_local_image_without_embedded_key():
    with tempfile.TemporaryDirectory() as directory:
        with patch.dict(os.environ, {}, clear=True):
            load_api_key(Path(directory, "missing"))
            assert "GEMINI_API_KEY" not in os.environ
