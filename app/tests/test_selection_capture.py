"""Timing of the synthetic Ctrl+C in capture_selected_text. Keyboard and clipboard
calls are faked: no keys are sent and the real clipboard is never touched."""
from __future__ import annotations

import threading
import time

import pytest

import hotkey


@pytest.fixture
def silent_ctrl_c(monkeypatch: pytest.MonkeyPatch) -> dict[str, int]:
    """Ctrl+C that copies nothing until a test bumps `state["seq"]`."""
    state = {"seq": 1}
    monkeypatch.setattr(hotkey.user32, "keybd_event", lambda *a: None)
    monkeypatch.setattr(hotkey.user32, "MapVirtualKeyW", lambda *a: 0)
    monkeypatch.setattr(hotkey.user32, "GetClipboardSequenceNumber", lambda: state["seq"])
    return state


def _timed_read(**kwargs: object) -> tuple[str, float]:
    t0 = time.monotonic()
    out = hotkey._send_ctrl_c_and_read(**kwargs)  # type: ignore[arg-type]
    return out, time.monotonic() - t0


def test_waits_full_timeout_without_a_hint(silent_ctrl_c: dict[str, int]) -> None:
    out, took = _timed_read(timeout_s=0.35)
    assert out == ""
    assert took >= 0.34


def test_stops_early_when_uia_saw_no_selection(silent_ctrl_c: dict[str, int]) -> None:
    hint = threading.Event()
    hint.set()
    out, took = _timed_read(timeout_s=0.35, give_up=hint)
    assert out == ""
    assert 0.14 <= took < 0.30


def test_hint_never_cuts_below_min_wait(
    silent_ctrl_c: dict[str, int], monkeypatch: pytest.MonkeyPatch
) -> None:
    # A slow copy that lands inside the minimum wait is still caught even with the hint.
    monkeypatch.setattr(hotkey, "get_clipboard_text", lambda: "選取的文字")
    hint = threading.Event()
    hint.set()
    threading.Timer(0.08, lambda: silent_ctrl_c.update(seq=2)).start()
    out, _ = _timed_read(timeout_s=0.35, give_up=hint)
    assert out == "選取的文字"
