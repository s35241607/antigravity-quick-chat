from __future__ import annotations

import time

import history


def _rec(conv: str, user: str, assistant: str, ts: int | None = None, **extra: object) -> dict:
    return {"conv": conv, "preset": "casual", "presetName": "閒聊", "user": user, "assistant": assistant, "ts": ts, **extra}


def test_append_search_and_open() -> None:
    now = int(time.time() * 1000)
    assert history.append(_rec("a", "Hello world", "你好世界", now - 1000))
    assert history.append(_rec("a", "second", "**第二**", now))
    assert history.append(_rec("b", "other", "別的", now - 5000))

    rows = history.search("")
    assert [r["conv"] for r in rows] == ["a", "b"]  # newest conversation first, one row each
    assert rows[0]["snippet"] == "第二"  # markdown stripped

    assert [r["conv"] for r in history.search("WORLD")] == ["a"]  # case-insensitive
    assert [t["user"] for t in history.get_conversation("a")] == ["Hello world", "second"]


def test_empty_answers_and_missing_conv_are_not_saved() -> None:
    assert not history.append(_rec("a", "q", "   "))
    assert not history.append(_rec("", "q", "answer"))
    assert history.search("") == []


def test_attachments_are_names_only_and_fields_are_clipped() -> None:
    history.append(_rec("a", "x" * 200_000, "y", attachments=["a.png", {"data": "zzz"}]))
    turn = history.get_conversation("a")[0]
    assert len(turn["user"]) == history.MAX_FIELD_CHARS
    assert all(isinstance(a, str) for a in turn["attachments"])


def test_torn_line_does_not_hide_other_records() -> None:
    history.append(_rec("a", "q", "ok"))
    path = next(history.history_dir().glob("*.jsonl"))
    with path.open("a", encoding="utf-8") as fh:
        fh.write('{"conv": "b", "assist')
    assert [r["conv"] for r in history.search("")] == ["a"]


def test_purge_and_delete() -> None:
    now = int(time.time() * 1000)
    history.append(_rec("old", "q", "a", now - 40 * 86_400_000))
    history.append(_rec("new", "q", "a", now))
    assert history.purge_older_than(0) == 0  # 0 keeps everything
    assert history.purge_older_than(30) == 1
    assert [r["conv"] for r in history.search("")] == ["new"]
    assert history.delete("all") == 1
    assert list(history.history_dir().glob("*.jsonl")) == []
