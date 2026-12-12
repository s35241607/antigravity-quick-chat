"""What Flit writes to flit.log: chat turn outcomes without their text, and no window titles."""
from __future__ import annotations

import logging

import pytest

import hotkey
from agy_bridge import TurnLog


def _messages(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [r.getMessage() for r in caplog.records]


def test_turn_ok_logs_timing_and_length_not_text(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO, logger="flit")
    tl = TurnLog()
    tl.start("m1", "casual", "cc:claude-haiku-5-5@low")
    tl.observe({"type": "delta", "messageId": "m1", "text": "秘密回覆"})
    tl.observe({"type": "done", "messageId": "m1", "text": "秘密回覆全文"})
    msgs = _messages(caplog)
    assert len(msgs) == 1
    assert "chat turn ok [cc:claude-haiku-5-5@low]" in msgs[0]
    assert "first_token=" in msgs[0] and "chars=6" in msgs[0]
    assert "秘密" not in msgs[0]


def test_turn_failure_logs_one_line_error(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO, logger="flit")
    tl = TurnLog()
    tl.start("m2", "code", "gemini-4-hydrogen-low")
    tl.observe({"type": "error", "messageId": "m2", "error": "Not logged in\n  please run /login"})
    (rec,) = caplog.records
    assert rec.levelno == logging.WARNING
    assert "chat turn failed [gemini-4-hydrogen-low]" in rec.getMessage()
    assert "Not logged in please run /login" in rec.getMessage()


def test_stopped_turn_is_not_reported_as_failure(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO, logger="flit")
    tl = TurnLog()
    tl.start("m3", "translate", "codex:gpt-5")
    tl.stopped("translate")
    tl.observe({"type": "error", "messageId": "m3", "error": "process killed"})
    msgs = _messages(caplog)
    assert len(msgs) == 1 and "stopped by user [codex:gpt-5]" in msgs[0]


def test_open_turns_stay_bounded() -> None:
    tl = TurnLog()
    for i in range(TurnLog.MAX_OPEN + 20):
        tl.start(f"m{i}", "p", "x")
    assert len(tl._turns) == TurnLog.MAX_OPEN


def test_describe_window_leaves_out_title_by_default(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(hotkey, "get_process_image", lambda pid: r"C:\App\mail.exe")

    def fill(buf_text: str):  # type: ignore[no-untyped-def]
        def _fill(hwnd, buf, n):  # type: ignore[no-untyped-def]
            buf.value = buf_text
            return len(buf_text)
        return _fill

    monkeypatch.setattr(hotkey.user32, "GetClassNameW", fill("MailWnd"))
    monkeypatch.setattr(hotkey.user32, "GetWindowTextW", fill("RE: 薪資調整"))
    assert hotkey.describe_window(1, 2) == r"C:\App\mail.exe | MailWnd"
    assert hotkey.describe_window(1, 2, include_title=True).endswith("| RE: 薪資調整")
