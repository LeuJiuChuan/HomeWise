"""Check terminal animation, plain redirected output and thread cleanup."""

import io
import threading
from unittest.mock import patch

import io_manager


def test_terminal_progress_cycles_dots_and_updates_retry_label():
    output = io.StringIO()
    write = output.write
    frames = []
    loading_cycle = threading.Event()
    retry_cycle = threading.Event()

    def record_frame(text):
        written = write(text)
        if text.startswith("\r") and text.strip():
            frames.append(text.strip())
            if frames[-4:] == ["Loading.", "Loading..", "Loading...", "Loading."]:
                loading_cycle.set()
            if frames[-4:] == ["Retrying(1).", "Retrying(1)..", "Retrying(1)...", "Retrying(1)."]:
                retry_cycle.set()
        return written

    with (
        patch.object(io_manager.sys, "stdout", output),
        patch.object(output, "isatty", return_value=True),
        patch.object(output, "write", side_effect=record_frame),
    ):
        with io_manager.ai_progress(interval=0.01) as on_attempt:
            on_attempt(1)
            worker = next(thread for thread in threading.enumerate() if thread.name == "ai-progress")
            assert loading_cycle.wait(2), f"Loading did not cycle 1-3 dots: {frames}"
            on_attempt(2)
            assert retry_cycle.wait(2), f"Retrying did not cycle 1-3 dots: {frames}"
            on_attempt(3)

    assert "Retrying(2)." in frames
    assert not worker.is_alive(), "Animation thread continued after the AI finished"
    assert output.getvalue().endswith("\r" + " " * len("Retrying(2)...") + "\r")


def test_redirected_progress_prints_plain_lines():
    output = io.StringIO()
    with (
        patch.object(io_manager.sys, "stdout", output),
        patch.object(io_manager.threading, "Thread") as thread,
    ):
        with io_manager.ai_progress() as on_attempt:
            on_attempt(1)
            on_attempt(2)
            on_attempt(3)
    assert output.getvalue() == "Loading...\nRetrying(1)...\nRetrying(2)...\n"
    thread.assert_not_called()


def test_no_attempt_means_no_animation():
    """Cache hits and prompt-building failures never start the loading display."""
    output = io.StringIO()
    with (
        patch.object(io_manager.sys, "stdout", output),
        patch.object(output, "isatty", return_value=True),
        patch.object(io_manager.threading, "Thread") as thread,
    ):
        with io_manager.ai_progress():
            pass
    assert output.getvalue() == ""
    thread.assert_not_called()


def test_progress_stops_and_clears_on_interrupt():
    output = io.StringIO()
    with (
        patch.object(io_manager.sys, "stdout", output),
        patch.object(output, "isatty", return_value=True),
    ):
        try:
            with io_manager.ai_progress() as on_attempt:
                on_attempt(1)
                worker = next(thread for thread in threading.enumerate() if thread.name == "ai-progress")
                raise KeyboardInterrupt
        except KeyboardInterrupt:
            pass
    assert not worker.is_alive(), "Interrupt left the animation running"
    assert output.getvalue().endswith("\r")
    assert output.getvalue().split("\r")[-2].strip() == "", "Loading line was not cleared"
