"""Local conversation history: one JSON object per finished turn, in monthly
JSON Lines files under <data_dir>/history/. Nothing leaves the machine.

A record is {conv, preset, presetName, model, ts, user, assistant, attachments}, where
`ts` is epoch milliseconds and `attachments` holds file names only (never contents).
"""

from __future__ import annotations

import json
import logging
import re
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Iterator

from storage import get_data_dir

log = logging.getLogger("quick-chat")

_lock = threading.Lock()
MAX_FIELD_CHARS = 100_000
SNIPPET_CHARS = 160


def history_dir() -> Path:
    path = get_data_dir() / "history"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _month_files_newest_first() -> list[Path]:
    return sorted(history_dir().glob("*.jsonl"), reverse=True)


def _read(path: Path) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    try:
        with path.open(encoding="utf-8") as fh:
            for line in fh:
                try:
                    rec = json.loads(line)
                except ValueError:
                    continue  # a torn last line after a crash must not hide the rest
                if isinstance(rec, dict) and rec.get("conv"):
                    records.append(rec)
    except OSError:
        pass
    return records


def _records_newest_first() -> Iterator[dict[str, Any]]:
    for path in _month_files_newest_first():
        yield from reversed(_read(path))


def _rewrite(path: Path, records: list[dict[str, Any]]) -> None:
    if not records:
        path.unlink(missing_ok=True)
        return
    tmp = path.with_suffix(".tmp")
    tmp.write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records), encoding="utf-8"
    )
    tmp.replace(path)


def _clip(value: Any) -> str:
    return str(value or "")[:MAX_FIELD_CHARS]


def append(record: dict[str, Any]) -> bool:
    conv = str(record.get("conv") or "").strip()
    assistant = _clip(record.get("assistant"))
    if not conv or not assistant.strip():
        return False
    ts = record.get("ts")
    ts = int(ts) if isinstance(ts, (int, float)) and ts > 0 else int(time.time() * 1000)
    attachments = record.get("attachments")
    clean = {
        "conv": conv[:80],
        "preset": str(record.get("preset") or "")[:80],
        "presetName": str(record.get("presetName") or "")[:80],
        "model": str(record.get("model") or "")[:120],
        "ts": ts,
        "user": _clip(record.get("user")),
        "assistant": assistant,
        "attachments": [str(a)[:200] for a in attachments][:20] if isinstance(attachments, list) else [],
    }
    path = history_dir() / f"{datetime.fromtimestamp(ts / 1000):%Y-%m}.jsonl"
    with _lock:
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(clean, ensure_ascii=False) + "\n")
    return True


_TAG_RE = re.compile(r"\[/?(?:MAIN|ALT|ITEM)(?:\s+lang=[A-Za-z-]+)?\]", re.I)
_LINK_RE = re.compile(r"!?\[([^\]]*)\]\([^)]*\)")
_MARK_RE = re.compile(r"```[\w-]*|[*_`#>]+")


def _plain(text: str) -> str:
    """Markdown / translation-tag source → one line of readable text for list rows."""
    text = _TAG_RE.sub(" ", text)
    text = _LINK_RE.sub(r"\1", text)
    text = _MARK_RE.sub("", text)
    return " ".join(text.split())


def _snippet(text: str, query: str) -> str:
    flat = _plain(text)
    if not query:
        return flat[:SNIPPET_CHARS]
    idx = flat.lower().find(query.lower())
    if idx < 0:
        return flat[:SNIPPET_CHARS]
    start = max(0, idx - 40)
    prefix = "…" if start else ""
    return prefix + flat[start : start + SNIPPET_CHARS]


def search(query: str = "", limit: int = 50) -> list[dict[str, Any]]:
    """Newest conversations first, one row per conversation: its latest turn that
    matches `query` (case-insensitive substring of question, answer or preset name).
    An empty query lists the most recent conversations."""
    q = (query or "").strip().lower()
    limit = max(1, min(int(limit or 50), 200))
    best: dict[str, dict[str, Any]] = {}  # conv -> its newest matching turn
    with _lock:
        for rec in _records_newest_first():
            user = str(rec.get("user") or "")
            assistant = str(rec.get("assistant") or "")
            if q and q not in user.lower() and q not in assistant.lower() and q not in str(rec.get("presetName") or "").lower():
                continue
            prev = best.get(rec["conv"])
            if prev is None or int(rec.get("ts") or 0) > int(prev.get("ts") or 0):
                best[rec["conv"]] = rec
    rows: list[dict[str, Any]] = []
    for rec in sorted(best.values(), key=lambda r: int(r.get("ts") or 0), reverse=True)[:limit]:
        user = str(rec.get("user") or "")
        hit_in_user = bool(q) and q in user.lower()
        rows.append(
            {
                "conv": rec["conv"],
                "preset": rec.get("preset", ""),
                "presetName": rec.get("presetName", ""),
                "model": rec.get("model", ""),
                "ts": rec.get("ts", 0),
                "title": _snippet(user, "")[:80] or "（附件）",
                "snippet": _snippet(user if hit_in_user else str(rec.get("assistant") or ""), q),
            }
        )
    return rows


def get_conversation(conv: str) -> list[dict[str, Any]]:
    conv = str(conv or "")
    with _lock:
        turns = [r for path in _month_files_newest_first() for r in _read(path) if r["conv"] == conv]
    return sorted(turns, key=lambda r: r.get("ts", 0))


def delete(conv: str) -> int:
    """Delete one conversation, or everything with conv == "all". Returns turns removed."""
    removed = 0
    with _lock:
        for path in _month_files_newest_first():
            records = _read(path)
            keep = [] if conv == "all" else [r for r in records if r["conv"] != conv]
            if len(keep) != len(records):
                removed += len(records) - len(keep)
                _rewrite(path, keep)
    return removed


def purge_older_than(days: int) -> int:
    """Drop turns older than `days` (0 keeps everything). Returns turns removed."""
    if days <= 0:
        return 0
    cutoff_ms = int((time.time() - days * 86400) * 1000)
    cutoff_month = f"{datetime.fromtimestamp(cutoff_ms / 1000):%Y-%m}"
    removed = 0
    with _lock:
        for path in _month_files_newest_first():
            if path.stem > cutoff_month:
                continue
            records = _read(path)
            keep = [r for r in records if int(r.get("ts") or 0) >= cutoff_ms]
            if len(keep) != len(records):
                removed += len(records) - len(keep)
                _rewrite(path, keep)
    if removed:
        log.info("history: purged %d turns older than %d days", removed, days)
    return removed
