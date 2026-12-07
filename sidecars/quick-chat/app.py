from __future__ import annotations

import json
import logging
import os
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any

import pystray
import webview
from PIL import Image, ImageDraw

from agy_bridge import (
    FALLBACK_MODELS,
    AgyBridge,
    fetch_available_models,
    fetch_model_quota,
    find_agy_executable,
)
from hotkey import (
    MultiHotkeyManager,
    ShowSignalListener,
    SingleInstanceLock,
    apply_window_chrome,
    capture_selected_text,
    copy_to_clipboard,
    force_foreground,
    describe_window,
    get_foreground_info,
    get_idle_ms,
    get_root_owner,
    get_screen_center,
    get_startup_enabled,
    resize_window_centered,
    set_app_user_model_id,
    set_startup_enabled,
    set_window_icon,
    set_window_topmost,
    signal_existing_instance,
)
from storage import clamp_ui_zoom, get_data_dir, is_light_skin, load_settings, save_settings
from tts_engine import synthesize_data_url

logging.basicConfig(
    filename=str(get_data_dir() / "quick-chat.log"),
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    encoding="utf-8",
)
log = logging.getLogger("quick-chat")

WINDOW_TITLE = "Antigravity Quick Chat"
WINDOW_WIDTH = 740
WINDOW_HEIGHT = 600
APP_DIR = Path(__file__).resolve().parent
ASSETS_DIR = APP_DIR / "assets"
APP_ICO_PATH = ASSETS_DIR / "app.ico"
TRAY_PNG_PATH = ASSETS_DIR / "tray.png"


def create_tray_image() -> Image.Image:
    if TRAY_PNG_PATH.exists():
        try:
            return Image.open(TRAY_PNG_PATH).convert("RGBA")
        except Exception:
            pass
    size = 64
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle(
        (4, 4, 60, 60),
        radius=16,
        fill=(24, 30, 48, 255),
        outline=(108, 140, 255, 255),
        width=3,
    )
    return img


class JsApi:
    """Clean facade exposed to window.pywebview.api."""

    def __init__(self, app: QuickChatApp) -> None:
        self._app = app

    def get_initial_state(self) -> dict[str, Any]:
        return self._app.get_initial_state()

    def send_message(
        self,
        preset_id: str,
        message_id: str,
        text: str,
        model_override: str = "",
        images: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        return self._app.send_message(preset_id, message_id, text, model_override, images)

    def stop_generation(self, preset_id: str) -> dict[str, Any]:
        return self._app.stop_generation(preset_id)

    def clear_session(self, preset_id: str) -> dict[str, Any]:
        return self._app.clear_session(preset_id)

    def prewarm_preset(self, preset_id: str, model_override: str = "") -> None:
        self._app.prewarm_preset(preset_id, model_override)

    def save_settings(self, next_settings: dict[str, Any]) -> dict[str, Any]:
        return self._app.save_settings(next_settings)

    def hide_window(self) -> None:
        self._app.hide_window()

    def set_file_dialog_open(self, is_open: bool) -> None:
        self._app.set_file_dialog_open(is_open)

    def toggle_always_on_top(self, value: bool) -> None:
        self._app.toggle_always_on_top(value)

    def open_login_terminal(self) -> None:
        self._app.open_login_terminal()

    def copy_text(self, text: str) -> None:
        self._app.copy_text(text)

    def synthesize_speech(
        self, text: str, lang: str = "", slow: bool = False
    ) -> dict[str, Any]:
        return synthesize_data_url(text, lang_hint=lang, slow=slow)

    def refresh_quota(self) -> list[dict[str, Any]]:
        return self._app.refresh_quota()

    def preview_theme(self, skin_id: str) -> None:
        self._app.preview_theme(skin_id)

    def preview_zoom(self, zoom: int, scale_window: bool | None = None) -> None:
        self._app.preview_zoom(zoom, scale_window)

    def set_zoom(
        self, zoom: int, scale_window: bool | None = None, persist: bool = True
    ) -> dict[str, Any]:
        return self._app.set_zoom(zoom, scale_window, persist)


class QuickChatApp:
    def __init__(self, show_on_start: bool = False) -> None:
        self.show_on_start = show_on_start
        self.settings = load_settings()
        self.settings["launchAtLogin"] = get_startup_enabled()
        self.models: list[dict[str, str]] = list(FALLBACK_MODELS)
        self.quota: list[dict[str, Any]] = []
        self.window: webview.Window | None = None
        self.visible: bool = False
        self.tray: pystray.Icon | None = None
        self._closing = False
        self._blur_hooked = False
        self._last_shown_at: float = 0.0
        self._suppress_blur_until: float = 0.0
        self._active_preset_id: str = str(self.settings.get("activePresetId") or "")
        self._model_overrides: dict[str, str] = {}
        self._lock = threading.Lock()
        self._toggle_lock = threading.Lock()
        # monotonic deadline while a native file picker is open (0 = none)
        self._file_dialog_until: float = 0.0

        self.bridge = AgyBridge(
            emit_event=self._emit_to_js,
            idle_reclaim_minutes=int(self.settings.get("idleReclaimMinutes", 30)),
            auto_clean=bool(self.settings.get("autoCleanConversations", True)),
        )
        self.hotkeys = MultiHotkeyManager(
            bindings={
                "toggle": self.settings.get("hotkey", "Alt+Space"),
                "translate": self.settings.get("translateHotkey", "Alt+Shift+T"),
            },
            callbacks={
                "toggle": self.toggle_window,
                "translate": self.trigger_selection_translate,
            },
        )
        self.show_signal = ShowSignalListener(on_show=self.show_window)

    def _emit_to_js(self, payload: dict[str, Any]) -> None:
        if not self.window:
            return
        try:
            serialized = json.dumps(payload, ensure_ascii=True)
            self.window.evaluate_js(
                f"window.__quickChatEvent && window.__quickChatEvent({serialized});"
            )
        except Exception:
            pass

    def _emit_action_to_js(self, payload: dict[str, Any]) -> None:
        if not self.window:
            return
        try:
            serialized = json.dumps(payload, ensure_ascii=True)
            self.window.evaluate_js(
                f"window.__quickChatAction && window.__quickChatAction({serialized});"
            )
        except Exception:
            pass

    def _find_preset(self, preset_id: str) -> dict[str, Any]:
        for preset in self.settings.get("presets", []):
            if preset.get("id") == preset_id:
                return preset
        presets = self.settings.get("presets", [])
        return presets[0] if presets else {}

    def get_initial_state(self) -> dict[str, Any]:
        toggle_ok, toggle_err = self.hotkeys.get_status("toggle")
        trans_ok, trans_err = self.hotkeys.get_status("translate")
        return {
            "settings": self.settings,
            "models": self.models,
            "quota": self.quota,
            "hotkeyActive": toggle_ok,
            "hotkeyError": toggle_err,
            "translateHotkeyActive": trans_ok,
            "translateHotkeyError": trans_err,
        }

    def refresh_quota(self) -> list[dict[str, Any]]:
        groups = fetch_model_quota()
        if groups:
            self.quota = groups
            self._emit_to_js({"type": "quota", "presetId": "", "quota": groups})
        return self.quota

    def preview_theme(self, skin_id: str) -> None:
        hwnd = self._get_native_hwnd()
        if hwnd:
            apply_window_chrome(hwnd, dark=not is_light_skin(skin_id))

    def _suppress_blur(self, seconds: float = 2.0) -> None:
        self._suppress_blur_until = max(self._suppress_blur_until, time.monotonic() + seconds)

    def _get_target_window_size(self, zoom_pct: int, scale_with_zoom: bool) -> tuple[int, int]:
        if not scale_with_zoom:
            return WINDOW_WIDTH, WINDOW_HEIGHT
        factor = clamp_ui_zoom(zoom_pct) / 100.0
        return (
            max(500, int(round(WINDOW_WIDTH * factor))),
            max(420, int(round(WINDOW_HEIGHT * factor))),
        )

    def _apply_window_zoom(
        self, zoom_pct: int | None = None, scale_with_zoom: bool | None = None
    ) -> None:
        hwnd = self._get_native_hwnd()
        if not hwnd:
            return
        z = clamp_ui_zoom(self.settings.get("uiZoom", 100) if zoom_pct is None else zoom_pct)
        sw = (
            bool(self.settings.get("scaleWindowWithZoom", True))
            if scale_with_zoom is None
            else bool(scale_with_zoom)
        )
        w, h = self._get_target_window_size(z, sw)
        self._suppress_blur(2.0)
        resize_window_centered(hwnd, w, h, min_logical_width=500, min_logical_height=420)

    def preview_zoom(self, zoom: int, scale_window: bool | None = None) -> None:
        z = clamp_ui_zoom(zoom)
        sw = (
            bool(self.settings.get("scaleWindowWithZoom", True))
            if scale_window is None
            else bool(scale_window)
        )
        self._apply_window_zoom(z, sw)

    def set_zoom(
        self, zoom: int, scale_window: bool | None = None, persist: bool = True
    ) -> dict[str, Any]:
        z = clamp_ui_zoom(zoom)
        self.settings["uiZoom"] = z
        if scale_window is not None:
            self.settings["scaleWindowWithZoom"] = bool(scale_window)
        sw = bool(self.settings.get("scaleWindowWithZoom", True))
        self._apply_window_zoom(z, sw)
        if persist:
            self.settings = save_settings(self.settings)
        return {"ok": True, "uiZoom": z, "scaleWindowWithZoom": sw}

    def prewarm_preset(self, preset_id: str, model_override: str = "") -> None:
        if preset_id:
            self._active_preset_id = preset_id
        if preset_id and model_override:
            self._model_overrides[preset_id] = model_override
        if not self.settings.get("prewarmEnabled", True):
            return
        if (self.settings.get("geminiApiKey") or "").strip():
            return
        preset = self._find_preset(preset_id)
        model = (
            model_override
            or preset.get("model")
            or self.settings.get("defaultModel", "gemini-4-hydrogen-low")
        )
        self.bridge.prewarm(preset_id, preset.get("systemPrompt", ""), model)

    def send_message(
        self,
        preset_id: str,
        message_id: str,
        text: str,
        model_override: str = "",
        images: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        self._suppress_blur(2.0)
        if preset_id:
            self._active_preset_id = preset_id
        if preset_id and model_override:
            self._model_overrides[preset_id] = model_override
        preset = self._find_preset(preset_id)
        model = (
            model_override
            or preset.get("model")
            or self.settings.get("defaultModel", "gemini-4-hydrogen-low")
        )
        system_prompt = preset.get("systemPrompt", "")
        auto_clean = bool(self.settings.get("autoCleanConversations", True))
        api_key = str(self.settings.get("geminiApiKey") or "")
        try:
            self.bridge.send_message(
                preset_id=preset_id,
                message_id=message_id,
                text=text,
                system_prompt=system_prompt,
                model=model,
                auto_clean=auto_clean,
                gemini_api_key=api_key,
                images=images or [],
            )
            return {"ok": True}
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    def stop_generation(self, preset_id: str) -> dict[str, Any]:
        auto_clean = bool(self.settings.get("autoCleanConversations", True))
        self.bridge.stop_generation(preset_id, auto_clean=auto_clean)
        return {"ok": True}

    def clear_session(self, preset_id: str) -> dict[str, Any]:
        auto_clean = bool(self.settings.get("autoCleanConversations", True))
        self.bridge.clear_session(preset_id, auto_clean=auto_clean)
        self.prewarm_preset(preset_id)
        return {"ok": True}

    def save_settings(self, next_settings: dict[str, Any]) -> dict[str, Any]:
        old_hotkey = self.settings.get("hotkey", "Alt+Space")
        old_trans_hk = self.settings.get("translateHotkey", "Alt+Shift+T")
        old_presets = {p["id"]: p.get("systemPrompt", "") for p in self.settings.get("presets", [])}
        old_zoom = clamp_ui_zoom(self.settings.get("uiZoom", 100))
        old_scale_win = bool(self.settings.get("scaleWindowWithZoom", True))

        # Sync Windows Startup shortcut if changed
        want_startup = bool(next_settings.get("launchAtLogin", False))
        pythonw = APP_DIR / ".venv" / "Scripts" / "pythonw.exe"
        if not pythonw.exists():
            pythonw = Path(sys.executable)
        actual_startup = set_startup_enabled(want_startup, pythonw, Path(__file__).resolve())
        next_settings["launchAtLogin"] = actual_startup

        self.settings = save_settings(next_settings)
        if self.settings.get("activePresetId"):
            self._active_preset_id = str(self.settings["activePresetId"])

        auto_clean = bool(self.settings.get("autoCleanConversations", True))
        self.bridge.configure(
            idle_reclaim_minutes=int(self.settings.get("idleReclaimMinutes", 30)),
            auto_clean=auto_clean,
        )

        for p in self.settings.get("presets", []):
            pid = p.get("id")
            if pid in old_presets and old_presets[pid] != p.get("systemPrompt", ""):
                self.bridge.clear_session(pid, auto_clean=auto_clean)

        if self.window:
            try:
                hwnd = self._get_native_hwnd()
                set_window_topmost(hwnd, bool(self.settings.get("alwaysOnTop", True)))
                apply_window_chrome(
                    hwnd,
                    dark=not is_light_skin(self.settings.get("theme", "midnight")),
                )
                new_zoom = clamp_ui_zoom(self.settings.get("uiZoom", 100))
                new_scale_win = bool(self.settings.get("scaleWindowWithZoom", True))
                if new_zoom != old_zoom or new_scale_win != old_scale_win:
                    self._apply_window_zoom(new_zoom, new_scale_win)
            except Exception:
                pass

        new_hotkey = self.settings.get("hotkey", "Alt+Space")
        new_trans_hk = self.settings.get("translateHotkey", "Alt+Shift+T")
        if new_hotkey != old_hotkey or new_trans_hk != old_trans_hk:
            self.hotkeys.update_hotkeys({"toggle": new_hotkey, "translate": new_trans_hk})
            if self.tray:
                self.tray.title = f"Antigravity Quick Chat ({new_hotkey})"

        toggle_ok, toggle_err = self.hotkeys.get_status("toggle")
        trans_ok, trans_err = self.hotkeys.get_status("translate")
        return {
            "ok": True,
            "hotkeyActive": toggle_ok,
            "hotkeyError": toggle_err,
            "translateHotkeyActive": trans_ok,
            "translateHotkeyError": trans_err,
            "launchAtLogin": actual_startup,
        }

    def hide_window(self) -> None:
        with self._lock:
            if not self.window:
                return
            if not self.visible:
                return
            try:
                log.info("hide_window called (hwnd=%s)", self._get_native_hwnd())
                # Flip first so the Deactivate fired by Hide() doesn't queue a second hide.
                self.visible = False
                self.window.hide()
            except Exception:
                log.exception("hide_window failed")

    def _get_native_hwnd(self) -> int:
        try:
            if self.window and getattr(self.window, "native", None) is not None:
                return int(self.window.native.Handle.ToInt64())
        except Exception:
            pass
        return 0

    def _apply_native_icon(self, hwnd: int) -> None:
        if not APP_ICO_PATH.exists():
            return
        ico_str = str(APP_ICO_PATH)
        if hwnd:
            set_window_icon(hwnd, ico_str)
        try:
            if self.window and getattr(self.window, "native", None) is not None:
                import System.Drawing as WinDrawing  # type: ignore

                form = self.window.native
                ico_obj = WinDrawing.Icon(ico_str)
                if form.InvokeRequired:
                    from System import Action  # type: ignore

                    form.Invoke(Action(lambda: setattr(form, "Icon", ico_obj)))
                else:
                    form.Icon = ico_obj
        except Exception:
            pass

    def _hook_blur_event(self) -> None:
        if self._blur_hooked:
            return
        try:
            if self.window and getattr(self.window, "native", None) is not None:
                form = self.window.native

                def _on_deactivate(_sender: Any, _args: Any) -> None:
                    if not self.visible:
                        return
                    if bool(self.settings.get("alwaysOnTop", True)):
                        return
                    if not bool(self.settings.get("hideOnBlur", True)):
                        return
                    blur_at = time.monotonic()
                    if blur_at < self._suppress_blur_until:
                        log.info("ignored deactivate: within post-action blur guard")
                        return
                    if self.bridge.has_active_streams():
                        log.info("ignored deactivate: active stream in progress")
                        return
                    # Snapshot input idleness *now*: a real blur follows a click /
                    # Alt+Tab, a focus steal by another program does not.
                    idle_ms = get_idle_ms()
                    threading.Thread(
                        target=self._hide_if_really_blurred,
                        args=(idle_ms, blur_at),
                        daemon=True,
                    ).start()

                form.Deactivate += _on_deactivate
                self._blur_hooked = True
                log.info("WinForms Deactivate (hide-on-blur) hooked")
        except Exception:
            log.exception("Failed to hook Deactivate event")

    def set_file_dialog_open(self, is_open: bool) -> None:
        if is_open:
            # Safety expiry in case the UI never reports the dialog closing.
            self._file_dialog_until = time.monotonic() + 600
            log.info("file dialog opened; hide-on-blur suspended")
            return
        self._file_dialog_until = 0.0
        log.info("file dialog closed; hide-on-blur resumed")
        if self.visible:
            force_foreground(
                WINDOW_TITLE,
                always_on_top=bool(self.settings.get("alwaysOnTop", True)),
                hwnd=self._get_native_hwnd(),
            )

    def _is_agy_related_window(self, fg_pid: int, who: str) -> bool:
        if fg_pid and fg_pid in self.bridge.get_child_pids():
            return True
        exe_path = who.split(" | ", 1)[0].strip().lower()
        exe_name = os.path.basename(exe_path)
        if exe_name == "agy.exe" or "\\agy\\" in exe_path or "/agy/" in exe_path:
            return True
        if exe_name in ("conhost.exe", "openconsole.exe") and "agy.exe" in who.lower():
            return True
        return False

    def _hide_if_really_blurred(self, idle_ms_at_blur: int = 0, blur_at: float = 0.0) -> None:
        """Deactivate can fire spuriously right after showing (focus bouncing between
        the form, the WebView2 child and the previously active app). Only hide once the
        foreground has settled on a window that isn't ours."""
        shown_at = self._last_shown_at
        delay = max(0.2, 0.8 - (time.monotonic() - shown_at))
        time.sleep(delay)
        if not self.visible or self._last_shown_at != shown_at:
            return
        now = time.monotonic()
        if self.bridge.has_active_streams():
            log.info("ignored deactivate: active stream in progress")
            return
        if now < self._suppress_blur_until or (blur_at and blur_at < self._suppress_blur_until):
            log.info("ignored deactivate: within post-action blur guard")
            return
        own_pid = os.getpid()
        fg_hwnd, fg_pid = get_foreground_info()
        if not fg_hwnd:
            time.sleep(0.15)
            fg_hwnd, fg_pid = get_foreground_info()
        if not fg_hwnd or fg_pid == own_pid:
            log.info("ignored spurious deactivate (fg=%s pid=%s)", fg_hwnd, fg_pid)
            return
        if now < self._file_dialog_until:
            log.info("ignored deactivate: file dialog open (fg=%s)", fg_hwnd)
            return
        own_hwnd = self._get_native_hwnd()
        if own_hwnd and get_root_owner(fg_hwnd) == own_hwnd:
            log.info("ignored deactivate: owned dialog in front (fg=%s)", fg_hwnd)
            return
        who = describe_window(fg_hwnd, fg_pid)
        if self._is_agy_related_window(fg_pid, who):
            log.info("ignored deactivate: background agy process focus bounce (pid=%s [%s])", fg_pid, who)
            return
        if idle_ms_at_blur > 1200:
            log.info(
                "focus stolen without user input (idle %sms) by pid=%s [%s]; keeping window",
                idle_ms_at_blur, fg_pid, who,
            )
            return
        log.info("hide on blur (idle %sms) -> pid=%s [%s]", idle_ms_at_blur, fg_pid, who)
        self.hide_window()

    def show_window(self) -> None:
        hwnd = 0
        with self._lock:
            if not self.window:
                return
            try:
                hwnd = self._get_native_hwnd()
                self._last_shown_at = time.monotonic()
                log.info("show_window called (hwnd=%s)", hwnd)
                self.window.show()
                hwnd = self._get_native_hwnd()
                self.visible = True
            except Exception:
                log.exception("show_window failed")
        if hwnd:
            apply_window_chrome(
                hwnd,
                dark=not is_light_skin(self.settings.get("theme", "midnight")),
            )
            if APP_ICO_PATH.exists():
                set_window_icon(hwnd, str(APP_ICO_PATH))
        self._hook_blur_event()
        force_foreground(
            WINDOW_TITLE,
            always_on_top=bool(self.settings.get("alwaysOnTop", True)),
            hwnd=hwnd,
        )
        try:
            if self.window:
                self.window.evaluate_js("window.__quickChatFocus && window.__quickChatFocus();")
        except Exception:
            log.exception("focus js failed")
        active_id = self._active_preset_id or self.settings.get("activePresetId") or (
            self.settings.get("presets", [{}])[0].get("id", "translate")
        )
        self.prewarm_preset(active_id, self._model_overrides.get(active_id, ""))

    def toggle_window(self) -> None:
        # Drop presses that arrive while a previous show/hide is still running.
        if not self._toggle_lock.acquire(blocking=False):
            log.info("toggle_window ignored (busy)")
            return
        try:
            log.info("toggle_window triggered (visible=%s)", self.visible)
            own_hwnd = self._get_native_hwnd()
            if self.visible and own_hwnd and get_foreground_info()[0] != own_hwnd:
                # Visible but covered (e.g. focus was stolen): bring it back, don't hide.
                log.info("window visible but not foreground; bringing to front")
                self.show_window()
            elif self.visible:
                self.hide_window()
            else:
                self.show_window()
        finally:
            self._toggle_lock.release()

    def trigger_selection_translate(self) -> None:
        log.info("selection translate triggered")
        text = capture_selected_text(restore_previous=True)
        self.show_window()
        self._emit_action_to_js({"type": "translateSelection", "text": text})

    def toggle_always_on_top(self, value: bool) -> None:
        self.settings["alwaysOnTop"] = bool(value)
        save_settings(self.settings)
        set_window_topmost(self._get_native_hwnd(), bool(value))
        log.info("toggle_always_on_top -> %s", bool(value))

    def open_login_terminal(self) -> None:
        agy = find_agy_executable()
        if not agy:
            return
        try:
            subprocess.Popen(
                ["cmd.exe", "/k", agy],
                creationflags=subprocess.CREATE_NEW_CONSOLE,
            )
        except Exception:
            pass

    def copy_text(self, text: str) -> None:
        copy_to_clipboard(text)

    def _on_window_closing(self) -> bool:
        if self._closing:
            return True
        self.hide_window()
        return False

    def _start_tray(self) -> None:
        def _toggle(_icon: pystray.Icon, _item: pystray.MenuItem) -> None:
            self.toggle_window()

        def _quit(_icon: pystray.Icon, _item: pystray.MenuItem) -> None:
            self.shutdown()

        menu = pystray.Menu(
            pystray.MenuItem("顯示 / 隱藏 Quick Chat", _toggle, default=True),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("結束 Quick Chat", _quit),
        )
        self.tray = pystray.Icon(
            "antigravity_quick_chat",
            create_tray_image(),
            f"Antigravity Quick Chat ({self.settings.get('hotkey', 'Alt+Space')})",
            menu,
        )
        threading.Thread(target=self.tray.run, daemon=True, name="QuickChatTray").start()

    def shutdown(self) -> None:
        if self._closing:
            return
        self._closing = True
        self.show_signal.stop()
        self.hotkeys.stop()
        auto_clean = bool(self.settings.get("autoCleanConversations", True))
        self.bridge.cleanup_all(auto_clean=auto_clean)
        if self.tray:
            try:
                self.tray.stop()
            except Exception:
                pass
        if self.window:
            try:
                self.window.destroy()
            except Exception:
                pass

    def run(self) -> None:
        def _load_models_and_quota() -> None:
            self.models = fetch_available_models()
            self.refresh_quota()

        threading.Thread(target=_load_models_and_quota, daemon=True, name="QuickChatModels").start()

        ui_file = APP_DIR / "ui" / "index.html"
        if not ui_file.exists():
            raise FileNotFoundError(f"找不到前端畫面：{ui_file}")
        html_content = ui_file.read_text(encoding="utf-8")

        init_w, init_h = self._get_target_window_size(
            int(self.settings.get("uiZoom", 100)),
            bool(self.settings.get("scaleWindowWithZoom", True)),
        )
        x, y = get_screen_center(init_w, init_h)
        self.window = webview.create_window(
            title=WINDOW_TITLE,
            html=html_content,
            js_api=JsApi(self),
            width=init_w,
            height=init_h,
            x=x,
            y=y,
            min_size=(500, 420),
            resizable=True,
            frameless=True,
            easy_drag=False,
            on_top=bool(self.settings.get("alwaysOnTop", True)),
            hidden=not self.show_on_start,
            background_color="#0e1117",
        )
        self.window.events.closing += self._on_window_closing

        def _on_started() -> None:
            log.info(
                "webview started; hotkeys toggle=%s translate=%s",
                self.settings.get("hotkey"),
                self.settings.get("translateHotkey"),
            )
            self.hotkeys.start()
            log.info("hotkey statuses: %s", self.hotkeys.statuses)
            self.show_signal.start()
            self._start_tray()
            hwnd = self._get_native_hwnd()
            log.info("initial hwnd=%s show_on_start=%s", hwnd, self.show_on_start)
            apply_window_chrome(
                hwnd,
                dark=not is_light_skin(self.settings.get("theme", "midnight")),
            )
            self._apply_native_icon(hwnd)
            if bool(self.settings.get("scaleWindowWithZoom", True)):
                self._apply_window_zoom()
            self._hook_blur_event()
            active_id = self.settings.get("activePresetId") or (
                self.settings.get("presets", [{}])[0].get("id", "translate")
            )
            self.prewarm_preset(active_id)
            if self.show_on_start:
                self.visible = True
                self._last_shown_at = time.monotonic()
                force_foreground(
                    WINDOW_TITLE,
                    always_on_top=bool(self.settings.get("alwaysOnTop", True)),
                    hwnd=hwnd,
                )

        webview.start(_on_started, gui="edgechromium", debug=False)


def main() -> None:
    set_app_user_model_id("Antigravity.QuickChat")
    lock = SingleInstanceLock()
    if not lock.acquire():
        if not signal_existing_instance():
            force_foreground(WINDOW_TITLE, always_on_top=True)
        sys.exit(0)

    show_on_start = "--show" in sys.argv
    app = QuickChatApp(show_on_start=show_on_start)
    try:
        app.run()
    finally:
        app.shutdown()
        lock.release()


if __name__ == "__main__":
    main()
