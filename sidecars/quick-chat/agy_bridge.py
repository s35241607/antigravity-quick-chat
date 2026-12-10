from __future__ import annotations

import base64
import json
import re
import logging
import os
import shutil
import subprocess
import threading
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from storage import get_scratch_dir

log = logging.getLogger("quick-chat")

CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
STARTF_USESHOWWINDOW = getattr(subprocess, "STARTF_USESHOWWINDOW", 0x00000001)


def _hidden_startupinfo() -> subprocess.STARTUPINFO | None:
    """Return a STARTUPINFO that hides any console window and avoids focus stealing."""
    if not hasattr(subprocess, "STARTUPINFO"):
        return None
    si = subprocess.STARTUPINFO()
    si.dwFlags |= STARTF_USESHOWWINDOW
    si.wShowWindow = 0  # SW_HIDE
    return si

FALLBACK_MODELS = [
    {"slug": "gemini-4-hydrogen-low", "label": "Gemini 4 Hydrogen (Low)"},
    {"slug": "gemini-4-hydrogen-medium", "label": "Gemini 4 Hydrogen (Medium)"},
    {"slug": "gemini-4-hydrogen-high", "label": "Gemini 4 Hydrogen (High)"},
    {"slug": "gemini-4-neon-medium", "label": "Gemini 4 Neon (Medium)"},
    {"slug": "gemini-4-neon-high", "label": "Gemini 4 Neon (High)"},
    {"slug": "claude-sonnet-5-5-medium", "label": "Claude Sonnet 5.5 (Medium)"},
]


def find_agy_executable() -> str | None:
    found = shutil.which("agy")
    if found:
        return found
    candidate = Path.home() / "AppData" / "Local" / "agy" / "bin" / "agy.exe"
    if candidate.exists():
        return str(candidate)
    return None


AGY_CLI_DIR = Path.home() / ".gemini" / "antigravity-cli"
AGY_UPDATE_STAMP = "last_check.timestamp"
SELF_UPDATE_INTERVAL_S = 6 * 3600
_self_update_lock = threading.Lock()


def suppress_agy_auto_update() -> None:
    """Keep agy's own auto-updater on its "checked recently" fast path.

    When agy's last update check is older than 15 minutes it spawns a
    background ``agy`` updater in a NEW console. That bypasses our
    CREATE_NO_WINDOW, so Windows Terminal (the default console host) flashes a
    black "Terminal" window and steals focus. Refreshing the stamp's mtime right
    before every spawn keeps agy from doing that; ``update_agy_async`` runs the
    update check ourselves, hidden, instead.
    """
    stamp = AGY_CLI_DIR / AGY_UPDATE_STAMP
    try:
        if AGY_CLI_DIR.is_dir():
            stamp.touch(exist_ok=True)
    except OSError:
        pass


def update_agy_async() -> None:
    """Run ``agy update`` hidden in the background, at most every 6 hours."""
    agy = find_agy_executable()
    if not agy or not AGY_CLI_DIR.is_dir():
        return
    marker = AGY_CLI_DIR / "quick_chat_update.timestamp"
    try:
        if time.time() - marker.stat().st_mtime < SELF_UPDATE_INTERVAL_S:
            return
    except OSError:
        pass

    def _run() -> None:
        if not _self_update_lock.acquire(blocking=False):
            return
        try:
            marker.touch(exist_ok=True)
            res = subprocess.run(
                [agy, "update"],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=180,
                stdin=subprocess.DEVNULL,
                creationflags=CREATE_NO_WINDOW,
                startupinfo=_hidden_startupinfo(),
            )
            tail = (res.stdout or res.stderr or "").strip().splitlines()
            log.info("agy update (hidden) rc=%s: %s", res.returncode, tail[-1] if tail else "")
        except Exception as exc:
            log.info("agy update (hidden) failed: %s", exc)
        finally:
            suppress_agy_auto_update()
            _self_update_lock.release()

    threading.Thread(target=_run, daemon=True, name="QuickChatAgyUpdate").start()


def fetch_available_models() -> list[dict[str, str]]:
    agy = find_agy_executable()
    if not agy:
        return FALLBACK_MODELS
    try:
        suppress_agy_auto_update()
        res = subprocess.run(
            [agy, "models"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=12,
            creationflags=CREATE_NO_WINDOW,
            startupinfo=_hidden_startupinfo(),
        )
        if res.returncode != 0:
            return FALLBACK_MODELS
        models: list[dict[str, str]] = []
        for line in res.stdout.splitlines():
            line = line.strip()
            if not line or "\t" not in line:
                continue
            slug, label = line.split("\t", 1)
            slug = slug.strip()
            label = label.strip()
            if slug and label and not slug.startswith("Fetching"):
                models.append({"slug": slug, "label": label})
        return models or FALLBACK_MODELS
    except Exception:
        return FALLBACK_MODELS


def fetch_model_quota() -> list[dict[str, Any]]:
    agy = find_agy_executable()
    if not agy:
        return []
    try:
        suppress_agy_auto_update()
        res = subprocess.run(
            [agy, "usage", "--json"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=12,
            creationflags=CREATE_NO_WINDOW,
            startupinfo=_hidden_startupinfo(),
        )
        if res.returncode != 0 or not res.stdout.strip():
            return []
        data = json.loads(res.stdout.strip())
        groups = (((data.get("command") or {}).get("data") or {}).get("groups")) or []
        parsed: list[dict[str, Any]] = []
        for g in groups:
            buckets = []
            for b in g.get("buckets") or []:
                frac = b.get("remaining_fraction")
                pct = int(round(float(frac) * 100)) if frac is not None else None
                buckets.append(
                    {
                        "id": b.get("id", ""),
                        "name": b.get("name", ""),
                        "window": b.get("window", ""),
                        "percent": pct,
                        "resetTime": b.get("reset_time", ""),
                        "description": b.get("description", ""),
                    }
                )
            parsed.append(
                {
                    "name": g.get("name", ""),
                    "description": g.get("description", ""),
                    "buckets": buckets,
                }
            )
        return parsed
    except Exception:
        return []


def clean_conversation_async(conversation_id: str | None) -> None:
    if not conversation_id:
        return
    agy = find_agy_executable()
    if not agy:
        return

    def _run() -> None:
        try:
            suppress_agy_auto_update()
            subprocess.run(
                [agy, "conversations", "clean", "--yes", conversation_id],
                capture_output=True,
                timeout=15,
                creationflags=CREATE_NO_WINDOW,
                startupinfo=_hidden_startupinfo(),
            )
        except Exception:
            pass

    threading.Thread(target=_run, daemon=True, name="QuickChatClean").start()


def _parse_data_url(data_url: str) -> tuple[str, bytes] | None:
    if not data_url.startswith("data:") or ";base64," not in data_url:
        return None
    header, b64 = data_url.split(";base64,", 1)
    mime = header[5:].strip() or "image/png"
    try:
        return mime, base64.b64decode(b64)
    except Exception:
        return None


# Attachment kinds the agy CLI's view_file can read (verified: text / PDF /
# audio / video are passed to the model; Office binaries are rejected).
ATTACHMENT_KIND_LABELS = {
    "image": "圖片",
    "pdf": "PDF",
    "audio": "音訊",
    "video": "影片",
    "text": "文字檔",
}


def _attachment_kind(att: dict[str, Any], mime: str) -> str:
    kind = str(att.get("kind") or "")
    if kind in ATTACHMENT_KIND_LABELS:
        return kind
    if mime.startswith("image/"):
        return "image"
    if mime == "application/pdf":
        return "pdf"
    if mime.startswith("audio/"):
        return "audio"
    if mime.startswith("video/"):
        return "video"
    return "text"


def _attachment_ext(att: dict[str, Any], mime: str) -> str:
    name = str(att.get("name") or "")
    ext = Path(name).suffix.lower().lstrip(".")
    if ext and re.fullmatch(r"[a-z0-9]{1,8}", ext):
        return ext
    if "jpeg" in mime or "jpg" in mime:
        return "jpg"
    for key in ("webp", "gif", "pdf", "mp3", "wav", "mp4", "webm"):
        if key in mime:
            return key
    return "png" if mime.startswith("image/") else "txt"


def _save_temp_attachments(attachments: list[dict[str, Any]]) -> list[tuple[Path, str, str]]:
    """Write pasted / picked attachments to the scratch dir so agy can view_file
    them. Returns (path, kind, display name) for each saved file."""
    saved: list[tuple[Path, str, str]] = []
    if not attachments:
        return saved
    scratch = get_scratch_dir()
    ts = int(time.time() * 1000)
    for idx, att in enumerate(attachments):
        parsed = _parse_data_url(str(att.get("dataUrl") or ""))
        if not parsed:
            continue
        mime, raw = parsed
        kind = _attachment_kind(att, mime)
        out_path = scratch / f"paste_{ts}_{idx}.{_attachment_ext(att, mime)}"
        out_path.write_bytes(raw)
        saved.append((out_path, kind, str(att.get("name") or out_path.name)))
    return saved


def _attachment_prompt(saved: list[tuple[Path, str, str]], text: str) -> str:
    if not saved:
        return text
    lines = "\n".join(
        f"- {path}（{ATTACHMENT_KIND_LABELS.get(kind, kind)}，原檔名：{name}）" for path, kind, name in saved
    )
    return (
        "使用者附上了以下本機檔案，請先使用 view_file 逐一讀取內容（圖片、PDF、音訊、影片與文字檔都可直接讀取）再回答：\n"
        f"{lines}\n\n{text}"
    )


@dataclass
class PresetSession:
    preset_id: str
    model: str
    proc: subprocess.Popen[str]
    conversation_id: str | None = None
    first_turn_sent: bool = False
    busy: bool = False
    current_message_id: str | None = None
    turn_start_time: float = 0.0
    last_activity: float = field(default_factory=time.monotonic)
    temp_files: list[Path] = field(default_factory=list)
    stderr_lines: list[str] = field(default_factory=list)
    lock: threading.Lock = field(default_factory=threading.Lock)


# Inline (selection action) sessions rotate: "__inline__" is a fresh, pre-initialised
# standby agy process; when an action runs it is promoted to "__inline_run__" and a new
# standby is spawned right away. Every action therefore starts on a clean conversation
# (agy re-sends ~2K extra context tokens per accumulated turn) without paying the ~3.6s
# process start-up, and the finished run is discarded.
INLINE_STANDBY = "__inline__"
INLINE_RUN = "__inline_run__"


class AgyBridge:
    def __init__(
        self,
        emit_event: Callable[[dict[str, Any]], None],
        idle_reclaim_minutes: int = 30,
        auto_clean: bool = True,
    ) -> None:
        self._emit = emit_event
        self._idle_reclaim_minutes = max(0, int(idle_reclaim_minutes))
        self._auto_clean = auto_clean
        self._sessions: dict[str, PresetSession] = {}
        self._api_histories: dict[str, list[dict[str, Any]]] = {}
        self._api_cancel: dict[str, threading.Event] = {}
        self._api_busy: set[str] = set()
        self._dispatching: set[str] = set()
        self._inline_callbacks: dict[str, Callable[[str, str | None], None]] = {}
        self._inline_delta_callbacks: dict[str, Callable[[str], None]] = {}
        self._lock = threading.Lock()
        # monotonic time of the most recent agy.exe spawn; used by the hide-on-blur
        # guard to ignore console-host focus flashes during CLI start-up.
        self._last_spawn_at = 0.0
        self._stop_reaper = threading.Event()
        threading.Thread(target=self._reaper_loop, daemon=True, name="QuickChatReaper").start()

    def has_active_streams(self) -> bool:
        with self._lock:
            if self._api_busy or self._dispatching:
                return True
            return any(sess.busy for sess in self._sessions.values())

    def has_recent_spawn(self, within_seconds: float = 12.0) -> bool:
        """True if an agy.exe process was started within the last `within_seconds`."""
        last = self._last_spawn_at
        return bool(last) and (time.monotonic() - last) <= within_seconds

    def get_child_pids(self) -> set[int]:
        with self._lock:
            return {
                sess.proc.pid
                for sess in self._sessions.values()
                if sess.proc.poll() is None and sess.proc.pid
            }

    def configure(self, idle_reclaim_minutes: int, auto_clean: bool) -> None:
        self._idle_reclaim_minutes = max(0, int(idle_reclaim_minutes))
        self._auto_clean = auto_clean

    def _reaper_loop(self) -> None:
        while not self._stop_reaper.wait(timeout=60.0):
            minutes = self._idle_reclaim_minutes
            if minutes <= 0:
                continue
            cutoff = time.monotonic() - (minutes * 60.0)
            to_reap: list[PresetSession] = []
            with self._lock:
                for pid, sess in list(self._sessions.items()):
                    if pid == INLINE_STANDBY:
                        # The single standby inline process is the selection-action fast
                        # path; reclaiming it would bring back the ~3.6s cold start.
                        continue
                    if not sess.busy and sess.last_activity < cutoff:
                        to_reap.append(self._sessions.pop(pid))
            for sess in to_reap:
                self._terminate_session(sess, auto_clean=self._auto_clean)
                self._emit(
                    {
                        "type": "status",
                        "presetId": sess.preset_id,
                        "statusText": "idle",
                    }
                )

    def _start_session(self, preset_id: str, model: str) -> PresetSession:
        agy = find_agy_executable()
        if not agy:
            raise RuntimeError("找不到 agy.exe，請確認已安裝 Antigravity CLI。")

        cmd = [
            agy,
            "--input-format",
            "stream-json",
            "--output-format",
            "stream-json",
            "--disable-slash-commands",
        ]
        if model:
            cmd.extend(["--model", model])
            if model.endswith("-low"):
                cmd.extend(["--effort", "low"])

        env = os.environ.copy()
        env["PYTHONUTF8"] = "1"

        suppress_agy_auto_update()
        self._last_spawn_at = time.monotonic()
        proc = subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            cwd=str(get_scratch_dir()),
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
            env=env,
            creationflags=CREATE_NO_WINDOW,
            startupinfo=_hidden_startupinfo(),
        )

        session = PresetSession(preset_id=preset_id, model=model, proc=proc)
        threading.Thread(
            target=self._read_stderr,
            args=(session,),
            daemon=True,
            name=f"AgyStderr-{preset_id}",
        ).start()
        threading.Thread(
            target=self._read_stdout,
            args=(session,),
            daemon=True,
            name=f"AgyStdout-{preset_id}",
        ).start()
        return session

    def _read_stderr(self, session: PresetSession) -> None:
        if not session.proc.stderr:
            return
        try:
            for line in session.proc.stderr:
                cleaned = line.strip()
                if cleaned:
                    session.stderr_lines.append(cleaned)
                    if len(session.stderr_lines) > 30:
                        session.stderr_lines.pop(0)
        except Exception:
            pass

    def _read_stdout(self, session: PresetSession) -> None:
        if not session.proc.stdout:
            return
        try:
            for raw_line in session.proc.stdout:
                line = raw_line.strip()
                if not line:
                    continue
                try:
                    event = json.loads(line)
                except json.JSONDecodeError:
                    continue

                ev_type = event.get("event")
                if ev_type == "init":
                    cid = event.get("conversation_id")
                    if cid:
                        session.conversation_id = cid
                elif ev_type == "step_update":
                    su = event.get("step_update") or {}
                    cid = su.get("conversation_id")
                    if cid:
                        session.conversation_id = cid
                    if su.get("step_type") == "agent_response":
                        delta = su.get("text_delta")
                        if delta:
                            session.last_activity = time.monotonic()
                            dcb = self._inline_delta_callbacks.get(session.current_message_id or "")
                            if dcb is not None:
                                try:
                                    dcb(delta)
                                except Exception:
                                    pass
                                continue
                            if session.preset_id in (INLINE_STANDBY, INLINE_RUN):
                                continue
                            self._emit(
                                {
                                    "type": "delta",
                                    "presetId": session.preset_id,
                                    "messageId": session.current_message_id,
                                    "text": delta,
                                }
                            )
                elif ev_type == "result":
                    res = event.get("result") or {}
                    cid = res.get("conversation_id")
                    if cid:
                        session.conversation_id = cid
                    session.last_activity = time.monotonic()

                    status = res.get("status")
                    msg_id = session.current_message_id
                    elapsed = (
                        round(time.perf_counter() - session.turn_start_time, 2)
                        if session.turn_start_time > 0
                        else res.get("duration_seconds")
                    )
                    session.busy = False
                    session.current_message_id = None
                    session.turn_start_time = 0.0

                    self._inline_delta_callbacks.pop(msg_id or "", None)
                    if status == "SUCCESS":
                        usage = res.get("usage") or {}
                        resp_text = res.get("response", "")
                        cb = self._inline_callbacks.pop(msg_id or "", None)
                        if cb is not None:
                            try:
                                cb(resp_text, None)
                            except Exception:
                                pass
                            continue
                        self._emit(
                            {
                                "type": "done",
                                "presetId": session.preset_id,
                                "messageId": msg_id,
                                "text": resp_text,
                                "durationSeconds": elapsed,
                                "totalTokens": usage.get("total_tokens"),
                            }
                        )
                    else:
                        err_msg = res.get("error") or f"執行未成功（狀態：{status}）"
                        cb = self._inline_callbacks.pop(msg_id or "", None)
                        if cb is not None:
                            try:
                                cb("", err_msg)
                            except Exception:
                                pass
                            continue
                        self._emit(
                            {
                                "type": "error",
                                "presetId": session.preset_id,
                                "messageId": msg_id,
                                "error": err_msg,
                            }
                        )
        except Exception:
            pass
        finally:
            if session.busy and session.current_message_id:
                msg_id = session.current_message_id
                session.busy = False
                session.current_message_id = None
                self._inline_delta_callbacks.pop(msg_id, None)
                err_tail = "\n".join(session.stderr_lines[-5:]).strip()
                err_final = err_tail or "背景 agy 程序意外中斷，請再試一次。"
                cb = self._inline_callbacks.pop(msg_id, None)
                if cb is not None:
                    try:
                        cb("", err_final)
                    except Exception:
                        pass
                else:
                    self._emit(
                        {
                            "type": "error",
                            "presetId": session.preset_id,
                            "messageId": msg_id,
                            "error": err_final,
                        }
                    )
            else:
                with self._lock:
                    is_current = self._sessions.get(session.preset_id) is session
                    if is_current:
                        self._sessions.pop(session.preset_id, None)
                if is_current:
                    self._emit(
                        {
                            "type": "status",
                            "presetId": session.preset_id,
                            "statusText": "idle",
                        }
                    )

    def _build_initial_instructions(self, system_prompt: str) -> str:
        parts = [
            "[Quick Chat Mode Instructions]\n"
            "You are running inside a pure-chat quick window. Reply directly, concisely, and helpfully "
            "without executing shell commands or editing files. Only use view_file if the user attaches local files "
            "(images, PDF, audio, video or text) to inspect."
        ]
        if system_prompt.strip():
            parts.append(f"[Persona / Theme Instructions]\n{system_prompt.strip()}")
        return "\n\n".join(parts)

    def prewarm(self, preset_id: str, system_prompt: str, model: str) -> None:
        """Spawn the background agy.exe process ahead of time so auth and CLI
        initialization finish before the user sends a message, with zero LLM
        round-trip and without blocking send_message."""
        _ = system_prompt

        def _worker() -> None:
            stale: PresetSession | None = None
            with self._lock:
                existing = self._sessions.get(preset_id)
                if existing and existing.proc.poll() is None:
                    if existing.busy:
                        return
                    if existing.model == model:
                        existing.last_activity = time.monotonic()
                        self._emit(
                            {
                                "type": "status",
                                "presetId": preset_id,
                                "statusText": "warm",
                            }
                        )
                        return
                    stale = self._sessions.pop(preset_id, None)
                try:
                    session = self._start_session(preset_id, model)
                except Exception:
                    return
                self._sessions[preset_id] = session

            if stale is not None:
                self._terminate_session(stale, auto_clean=self._auto_clean)

            self._emit(
                {
                    "type": "status",
                    "presetId": preset_id,
                    "statusText": "warm",
                }
            )

        threading.Thread(target=_worker, daemon=True, name=f"AgyPrewarm-{preset_id}").start()

    def _send_via_gemini_api(
        self,
        preset_id: str,
        message_id: str,
        text: str,
        system_prompt: str,
        api_key: str,
        images: list[dict[str, Any]],
    ) -> None:
        cancel_ev = threading.Event()
        self._api_cancel[preset_id] = cancel_ev
        with self._lock:
            self._api_busy.add(preset_id)
        history = self._api_histories.setdefault(preset_id, [])

        user_parts: list[dict[str, Any]] = []
        for att in images:
            parsed = _parse_data_url(str(att.get("dataUrl") or ""))
            if not parsed:
                continue
            mime, raw = parsed
            if _attachment_kind(att, mime) == "text":
                # Source / text files: send as text so arbitrary text/* mime types work.
                body = raw.decode("utf-8", errors="replace")
                user_parts.append({"text": f"[附件 {att.get('name') or 'file.txt'}]\n```\n{body}\n```"})
            else:
                user_parts.append(
                    {"inlineData": {"mimeType": mime, "data": base64.b64encode(raw).decode("ascii")}}
                )
        if text.strip():
            user_parts.append({"text": text})
        history.append({"role": "user", "parts": user_parts})

        def _stream() -> None:
            t0 = time.perf_counter()
            url = (
                "https://generativelanguage.googleapis.com/v1beta/models/"
                "gemini-2.5-flash:streamGenerateContent?alt=sse"
            )
            body: dict[str, Any] = {
                "contents": history,
                "generationConfig": {"temperature": 0.7},
            }
            if system_prompt.strip():
                body["systemInstruction"] = {"parts": [{"text": system_prompt.strip()}]}

            req = urllib.request.Request(
                url,
                data=json.dumps(body).encode("utf-8"),
                headers={
                    "Content-Type": "application/json",
                    "x-goog-api-key": api_key.strip(),
                },
                method="POST",
            )
            acc = []
            try:
                with urllib.request.urlopen(req, timeout=45) as resp:
                    for raw_line in resp:
                        if cancel_ev.is_set():
                            break
                        line = raw_line.decode("utf-8", errors="replace").strip()
                        if not line.startswith("data:"):
                            continue
                        payload_str = line[5:].strip()
                        if not payload_str or payload_str == "[DONE]":
                            continue
                        try:
                            chunk = json.loads(payload_str)
                        except json.JSONDecodeError:
                            continue
                        candidates = chunk.get("candidates") or []
                        if not candidates:
                            continue
                        parts = (candidates[0].get("content") or {}).get("parts") or []
                        for part in parts:
                            delta = part.get("text")
                            if delta:
                                acc.append(delta)
                                self._emit(
                                    {
                                        "type": "delta",
                                        "presetId": preset_id,
                                        "messageId": message_id,
                                        "text": delta,
                                    }
                                )
                full_text = "".join(acc)
                if full_text:
                    history.append({"role": "model", "parts": [{"text": full_text}]})
                self._emit(
                    {
                        "type": "done",
                        "presetId": preset_id,
                        "messageId": message_id,
                        "text": full_text,
                        "durationSeconds": round(time.perf_counter() - t0, 2),
                    }
                )
            except urllib.error.HTTPError as err:
                err_body = err.read().decode("utf-8", errors="replace")[:300]
                if history and history[-1].get("role") == "user":
                    history.pop()
                self._emit(
                    {
                        "type": "error",
                        "presetId": preset_id,
                        "messageId": message_id,
                        "error": f"Gemini API 錯誤 ({err.code})：{err_body}",
                    }
                )
            except Exception as exc:
                if history and history[-1].get("role") == "user":
                    history.pop()
                self._emit(
                    {
                        "type": "error",
                        "presetId": preset_id,
                        "messageId": message_id,
                        "error": f"Gemini API 連線失敗：{exc}",
                    }
                )
            finally:
                with self._lock:
                    self._api_busy.discard(preset_id)

        threading.Thread(target=_stream, daemon=True, name=f"GeminiApi-{preset_id}").start()

    def send_message(
        self,
        preset_id: str,
        message_id: str,
        text: str,
        system_prompt: str,
        model: str,
        auto_clean: bool = True,
        gemini_api_key: str = "",
        images: list[dict[str, Any]] | None = None,
    ) -> None:
        img_list = images or []
        if gemini_api_key and gemini_api_key.strip():
            self._send_via_gemini_api(preset_id, message_id, text, system_prompt, gemini_api_key, img_list)
            return

        with self._lock:
            self._dispatching.add(preset_id)

        def _dispatch() -> None:
            try:
                with self._lock:
                    session = self._sessions.get(preset_id)
                    need_new = (
                        session is None
                        or session.proc.poll() is not None
                        or session.model != model
                    )
                    if need_new:
                        if session is not None:
                            self._terminate_session(session, auto_clean=auto_clean)
                        session = self._start_session(preset_id, model)
                        self._sessions[preset_id] = session

                saved_files = _save_temp_attachments(img_list)

                with session.lock:
                    if session.busy:
                        self._emit(
                            {
                                "type": "error",
                                "presetId": preset_id,
                                "messageId": message_id,
                                "error": "目前這個主題仍在回覆中，請稍候或先點擊停止。",
                            }
                        )
                        return

                    session.temp_files.extend(path for path, _kind, _name in saved_files)
                    user_block = _attachment_prompt(saved_files, text)

                    if not session.first_turn_sent:
                        payload_text = (
                            self._build_initial_instructions(system_prompt)
                            + f"\n\n[User Message]\n{user_block}"
                        )
                        session.first_turn_sent = True
                    else:
                        payload_text = user_block

                    session.busy = True
                    session.current_message_id = message_id
                    session.turn_start_time = time.perf_counter()
                    session.last_activity = time.monotonic()

                    if not session.proc.stdin:
                        session.busy = False
                        raise RuntimeError("無法寫入 agy 串流管道。")

                    envelope = {"event": "user", "message": {"content": payload_text}}
                    session.proc.stdin.write(json.dumps(envelope, ensure_ascii=False) + "\n")
                    session.proc.stdin.flush()
            except Exception as exc:
                self._emit(
                    {
                        "type": "error",
                        "presetId": preset_id,
                        "messageId": message_id,
                        "error": str(exc),
                    }
                )
            finally:
                with self._lock:
                    self._dispatching.discard(preset_id)

        threading.Thread(target=_dispatch, daemon=True, name=f"AgySend-{preset_id}").start()

    def run_inline_oneshot(
        self,
        prompt_text: str,
        system_prompt: str,
        model: str,
        gemini_api_key: str,
        cancel_event: threading.Event,
        on_complete: Callable[[str, str | None], None],
        on_delta: Callable[[str], None] | None = None,
        keep_standby: bool = True,
    ) -> None:
        """Execute a silent background AI turn for in-place text replacement without
        touching the user's visible Quick Chat conversation history. `on_delta`
        receives streamed text chunks (agy path) as they arrive."""

        if gemini_api_key and gemini_api_key.strip():
            def _run_api() -> None:
                url = (
                    "https://generativelanguage.googleapis.com/v1beta/models/"
                    "gemini-2.5-flash:generateContent"
                )
                body: dict[str, Any] = {
                    "contents": [{"role": "user", "parts": [{"text": prompt_text}]}],
                    "generationConfig": {"temperature": 0.4},
                }
                if system_prompt.strip():
                    body["systemInstruction"] = {"parts": [{"text": system_prompt.strip()}]}
                req = urllib.request.Request(
                    url,
                    data=json.dumps(body).encode("utf-8"),
                    headers={
                        "Content-Type": "application/json",
                        "x-goog-api-key": gemini_api_key.strip(),
                    },
                    method="POST",
                )
                try:
                    with urllib.request.urlopen(req, timeout=30) as resp:
                        if cancel_event.is_set():
                            return
                        data = json.loads(resp.read().decode("utf-8", errors="replace"))
                        cands = data.get("candidates") or []
                        parts = ((cands[0].get("content") or {}).get("parts") or []) if cands else []
                        text_out = "".join(str(p.get("text") or "") for p in parts).strip()
                        if not cancel_event.is_set():
                            on_complete(text_out, None if text_out else "模型未回傳文字")
                except Exception as exc:
                    if not cancel_event.is_set():
                        on_complete("", f"API 連線失敗：{exc}")

            threading.Thread(target=_run_api, daemon=True, name="InlineGeminiApi").start()
            return

        msg_id = f"inline-{int(time.time() * 1000)}"

        served: dict[str, PresetSession] = {}

        def _cb(resp_text: str, err: str | None) -> None:
            # The run session is single-use: discard it once the turn is over.
            sess = served.get("session")
            if sess is not None:
                self._retire_inline_run(sess)
            if not cancel_event.is_set():
                on_complete(resp_text, err)

        self._inline_callbacks[msg_id] = _cb
        if on_delta is not None:
            def _dcb(delta: str) -> None:
                if not cancel_event.is_set():
                    on_delta(delta)

            self._inline_delta_callbacks[msg_id] = _dcb

        def _dispatch_inline() -> None:
            source = "standby"
            try:
                stale: list[PresetSession] = []
                with self._lock:
                    session = self._sessions.pop(INLINE_STANDBY, None)
                    usable = (
                        session is not None
                        and session.proc.poll() is None
                        and session.model == model
                        and not session.busy
                    )
                    if not usable:
                        if session is not None:
                            stale.append(session)
                        session = self._start_session(INLINE_RUN, model)
                        source = "cold-spawn"
                    session.preset_id = INLINE_RUN
                    previous_run = self._sessions.get(INLINE_RUN)
                    if previous_run is not None and previous_run is not session:
                        stale.append(previous_run)
                    self._sessions[INLINE_RUN] = session
                    served["session"] = session
                log.info("inline dispatch: session=%s model=%s", source, model)
                for old in stale:
                    threading.Thread(
                        target=self._terminate_session,
                        args=(old, self._auto_clean),
                        daemon=True,
                        name="InlineRetire",
                    ).start()
                # Refill the standby right away so the next action is warm too.
                if keep_standby:
                    self.prewarm(INLINE_STANDBY, "", model)

                if cancel_event.is_set():
                    self._inline_callbacks.pop(msg_id, None)
                    self._inline_delta_callbacks.pop(msg_id, None)
                    return

                with session.lock:
                    # Fresh conversation every time (rotation), so always send the
                    # compact instructions together with the task.
                    payload_text = (
                        self._build_initial_instructions(system_prompt)
                        + f"\n\n[Inline Replacement Task]\n{prompt_text}"
                    )
                    session.first_turn_sent = True
                    session.busy = True
                    session.current_message_id = msg_id
                    session.turn_start_time = time.perf_counter()
                    session.last_activity = time.monotonic()

                    if not session.proc.stdin:
                        session.busy = False
                        raise RuntimeError("無法寫入 agy 串流管道。")

                    envelope = {"event": "user", "message": {"content": payload_text}}
                    session.proc.stdin.write(json.dumps(envelope, ensure_ascii=False) + "\n")
                    session.proc.stdin.flush()
            except Exception as exc:
                self._inline_callbacks.pop(msg_id, None)
                self._inline_delta_callbacks.pop(msg_id, None)
                if not cancel_event.is_set():
                    on_complete("", str(exc))

        threading.Thread(target=_dispatch_inline, daemon=True, name="InlineAgySend").start()

    def _retire_inline_run(self, session: PresetSession) -> None:
        """Terminate a single-use inline run session once its turn has finished."""
        with self._lock:
            if self._sessions.get(INLINE_RUN) is session:
                self._sessions.pop(INLINE_RUN, None)
        threading.Thread(
            target=self._terminate_session,
            args=(session, self._auto_clean),
            daemon=True,
            name="InlineRetire",
        ).start()

    def cancel_inline(self) -> None:
        """Abort the running inline action. The warm standby stays untouched."""
        self._inline_callbacks.clear()
        self._inline_delta_callbacks.clear()
        with self._lock:
            session = self._sessions.pop(INLINE_RUN, None)
        if session:
            self._terminate_session(session, auto_clean=self._auto_clean)

    def _terminate_session(self, session: PresetSession, auto_clean: bool) -> None:
        session.busy = False
        session.current_message_id = None
        cid = session.conversation_id
        for tmp_file in session.temp_files:
            try:
                if tmp_file.exists():
                    tmp_file.unlink()
            except Exception:
                pass
        session.temp_files.clear()
        try:
            if session.proc.stdin:
                session.proc.stdin.close()
        except Exception:
            pass
        try:
            if session.proc.poll() is None:
                session.proc.terminate()
                try:
                    session.proc.wait(timeout=2.0)
                except subprocess.TimeoutExpired:
                    session.proc.kill()
        except Exception:
            pass
        if auto_clean and cid:
            clean_conversation_async(cid)

    def stop_generation(self, preset_id: str, auto_clean: bool = True) -> None:
        ev = self._api_cancel.get(preset_id)
        if ev:
            ev.set()
        with self._lock:
            self._api_busy.discard(preset_id)
            session = self._sessions.pop(preset_id, None)
        if session:
            self._terminate_session(session, auto_clean=auto_clean)

    def clear_session(self, preset_id: str, auto_clean: bool = True) -> None:
        self._api_histories.pop(preset_id, None)
        self.stop_generation(preset_id, auto_clean=auto_clean)

    def cleanup_all(self, auto_clean: bool = True) -> None:
        self._stop_reaper.set()
        for ev in self._api_cancel.values():
            ev.set()
        self._api_histories.clear()
        with self._lock:
            self._api_busy.clear()
            self._dispatching.clear()
            sessions = list(self._sessions.values())
            self._sessions.clear()
        for session in sessions:
            self._terminate_session(session, auto_clean=auto_clean)
