from __future__ import annotations

import logging
import threading
import time
from typing import Any, Callable

from hotkey import apply_window_chrome, force_foreground, get_foreground_info

log = logging.getLogger("quick-chat")

# Segoe Fluent Icons / MDL2 glyphs for the result-mode action buttons (same icons
# as the Web UI's Lucide Copy / ClipboardPaste / Check).
ICON_GLYPHS = {"copy": "", "paste": "", "check": ""}
SUCCESS_DARK = "#34D399"
SUCCESS_LIGHT = "#059669"

SKIN_PALETTES: dict[str, dict[str, Any]] = {
    "midnight": {
        "bg": "#141923",
        "elevated": "#1B2230",
        "hover": "#253044",
        "border": "#2B364B",
        "text": "#EEF2F8",
        "muted": "#8A98B0",
        "accent": "#60A5FA",
        "accent_bg": "#1B2C44",
        "danger": "#F87171",
        "light": False,
    },
    "sakura-night": {
        "bg": "#1C1420",
        "elevated": "#261B2C",
        "hover": "#35243D",
        "border": "#462E50",
        "text": "#FAF0F6",
        "muted": "#B597AC",
        "accent": "#F472B6",
        "accent_bg": "#3A1E33",
        "danger": "#FB7185",
        "light": False,
    },
    "cyberpunk": {
        "bg": "#10101E",
        "elevated": "#17172B",
        "hover": "#21213D",
        "border": "#1F5D6B",
        "text": "#EEF9FF",
        "muted": "#849FBC",
        "accent": "#00F0FF",
        "accent_bg": "#10323F",
        "danger": "#FF2A85",
        "light": False,
    },
    "matcha": {
        "bg": "#141C18",
        "elevated": "#1C2721",
        "hover": "#26362E",
        "border": "#2E4338",
        "text": "#ECF5EF",
        "muted": "#8FA998",
        "accent": "#4ADE80",
        "accent_bg": "#193424",
        "danger": "#F87171",
        "light": False,
    },
    "espresso": {
        "bg": "#1D1714",
        "elevated": "#28201B",
        "hover": "#362B24",
        "border": "#4A3A30",
        "text": "#F7EFE8",
        "muted": "#B49E8E",
        "accent": "#F59E0B",
        "accent_bg": "#3A2A15",
        "danger": "#F87171",
        "light": False,
    },
    "aurora": {
        "bg": "#101827",
        "elevated": "#172236",
        "hover": "#21314D",
        "border": "#29445C",
        "text": "#ECF8F9",
        "muted": "#8AA9B8",
        "accent": "#2DD4BF",
        "accent_bg": "#14343B",
        "danger": "#FB7185",
        "light": False,
    },
    "sakura-light": {
        "bg": "#FFFFFF",
        "elevated": "#FCEEF4",
        "hover": "#F9DFEA",
        "border": "#F2C6D9",
        "text": "#2C1622",
        "muted": "#8A6076",
        "accent": "#EC4899",
        "accent_bg": "#FDE4F0",
        "danger": "#E11D48",
        "light": True,
    },
    "nordic": {
        "bg": "#FFFFFF",
        "elevated": "#EFF1F5",
        "hover": "#E2E8F0",
        "border": "#D1D9E6",
        "text": "#111827",
        "muted": "#64748B",
        "accent": "#2563EB",
        "accent_bg": "#DBEAFE",
        "danger": "#DC2626",
        "light": True,
    },
    "cream": {
        "bg": "#FFFDF9",
        "elevated": "#F3ECE2",
        "hover": "#EAE0D0",
        "border": "#DDD0BD",
        "text": "#291E14",
        "muted": "#806B58",
        "accent": "#D97706",
        "accent_bg": "#FEF3C7",
        "danger": "#DC2626",
        "light": True,
    },
    "mint-breeze": {
        "bg": "#FFFFFF",
        "elevated": "#E7F6F0",
        "hover": "#D5EFE5",
        "border": "#BCE3D5",
        "text": "#102620",
        "muted": "#537A6F",
        "accent": "#0D9488",
        "accent_bg": "#CCFBF1",
        "danger": "#DC2626",
        "light": True,
    },
    "lavender-mist": {
        "bg": "#FFFFFF",
        "elevated": "#EFEAFD",
        "hover": "#E3DAFB",
        "border": "#D3C5F8",
        "text": "#1F1636",
        "muted": "#6B5D8C",
        "accent": "#7C3AED",
        "accent_bg": "#EDE9FE",
        "danger": "#E11D48",
        "light": True,
    },
    "sunset-peach": {
        "bg": "#FFFFFF",
        "elevated": "#FDEEE5",
        "hover": "#FBE0D0",
        "border": "#F5CCB4",
        "text": "#2D180E",
        "muted": "#8C5E48",
        "accent": "#EA580C",
        "accent_bg": "#FFEDD5",
        "danger": "#DC2626",
        "light": True,
    },
}


class FloatingSelectionTooltip:
    """Native WinForms floating pill toolbar anchored near the focused Windows text box
    / caret / cursor. Uses GDI TextRenderer.DrawText with exact pill background colors
    for razor-sharp dark/light text, and supports both action picking and inline busy status."""

    def __init__(
        self,
        get_host_form: Callable[[], Any],
        on_select_action: Callable[[str, str], None],
        on_custom: Callable[[str], None],
        on_dismiss: Callable[[bool], None],
        on_cancel_busy: Callable[[], None] | None = None,
        on_copy_result: Callable[[str], None] | None = None,
        on_paste_result: Callable[[str], None] | None = None,
        should_ignore_blur: Callable[[int, int], bool] | None = None,
    ) -> None:
        self._get_host_form = get_host_form
        # (fg_hwnd, fg_pid) -> True when the new foreground is a transient focus thief
        # (e.g. the console window flashed by a background agy.exe start-up).
        self._should_ignore_blur = should_ignore_blur
        self._on_select_action = on_select_action
        self._on_custom = on_custom
        self._on_dismiss = on_dismiss
        self._on_cancel_busy = on_cancel_busy
        self._on_copy_result = on_copy_result
        self._on_paste_result = on_paste_result
        self._result_text: str = ""
        self._result_box: Any = None
        self._result_font: Any = None
        self._form: Any = None
        self._timer: Any = None
        self._handlers: tuple[Any, ...] = ()
        self._mode: str = "actions"  # "actions" | "busy" | "error" | "result"
        self._status_text: str = ""
        self._anim_step: int = 0
        self._items: list[dict[str, Any]] = []
        self._rects: list[tuple[int, int, int, int, dict[str, Any]]] = []
        self._hover_idx: int = -1
        self._text: str = ""
        self._anchor: dict[str, int] = {}
        self._palette: dict[str, Any] = SKIN_PALETTES["midnight"]
        self._dpi_scale: float = 1.0
        self._visible: bool = False
        self._shown_at: float = 0.0
        self._font_label_family: str | None = None
        self._font_mono_family: str | None = None
        self._font_icon_family: str | None = None

    def show(
        self,
        text: str,
        actions: list[dict[str, Any]],
        anchor: dict[str, int],
        skin_id: str = "midnight",
        ui_zoom: int = 100,
    ) -> bool:
        host = self._get_host_form()
        if host is None:
            return False
        try:
            from System import Action  # type: ignore

            def _ui_show() -> None:
                self._show_on_ui_thread(text, actions, anchor, skin_id, ui_zoom)

            if host.InvokeRequired:
                host.BeginInvoke(Action(_ui_show))
            else:
                _ui_show()
            return True
        except Exception:
            log.exception("FloatingSelectionTooltip.show failed")
            return False

    def show_busy(self, action_name: str) -> None:
        host = self._get_host_form()
        if host is None:
            return
        try:
            from System import Action  # type: ignore

            def _ui_busy() -> None:
                self._show_status_on_ui_thread("busy", f"正在執行「{action_name}」")

            if host.InvokeRequired:
                host.BeginInvoke(Action(_ui_busy))
            else:
                _ui_busy()
        except Exception:
            log.exception("FloatingSelectionTooltip.show_busy failed")

    def show_error(self, message: str) -> None:
        host = self._get_host_form()
        if host is None:
            return
        try:
            from System import Action  # type: ignore

            short = (message or "執行失敗").splitlines()[0][:64]

            def _ui_err() -> None:
                self._show_status_on_ui_thread("error", short)

            if host.InvokeRequired:
                host.BeginInvoke(Action(_ui_err))
            else:
                _ui_err()
        except Exception:
            pass

    def show_result(self, title: str, result: str) -> None:
        """Show an AI result (e.g. translation of read-only text) inside the tooltip,
        with Copy / Paste / Close buttons, instead of replacing the selection."""
        host = self._get_host_form()
        if host is None:
            return
        try:
            from System import Action  # type: ignore

            def _ui_result() -> None:
                self._show_result_on_ui_thread(title, result)

            if host.InvokeRequired:
                host.BeginInvoke(Action(_ui_result))
            else:
                _ui_result()
        except Exception:
            log.exception("FloatingSelectionTooltip.show_result failed")

    def hide(self, restore_prev: bool = False) -> None:
        host = self._get_host_form()
        if host is None or self._form is None:
            return
        try:
            from System import Action  # type: ignore

            def _ui_hide() -> None:
                self._hide_on_ui_thread(restore_prev=restore_prev)

            if host.InvokeRequired:
                host.BeginInvoke(Action(_ui_hide))
            else:
                _ui_hide()
        except Exception:
            pass

    def dispose(self) -> None:
        host = self._get_host_form()
        if host is None or self._form is None:
            return
        try:
            from System import Action  # type: ignore

            def _ui_dispose() -> None:
                self._stop_timer()
                if self._form is not None:
                    try:
                        self._form.Close()
                        self._form.Dispose()
                    except Exception:
                        pass
                    self._form = None
                    self._handlers = ()
                    self._visible = False

            if host.InvokeRequired:
                host.BeginInvoke(Action(_ui_dispose))
            else:
                _ui_dispose()
        except Exception:
            pass

    def _stop_timer(self) -> None:
        if self._timer is not None:
            try:
                self._timer.Stop()
                self._timer.Dispose()
            except Exception:
                pass
            self._timer = None

    def _start_timer(self) -> None:
        self._stop_timer()
        import System.Windows.Forms as WF  # type: ignore

        timer = WF.Timer()
        timer.Interval = 340

        def _on_tick(_sender: Any, _e: Any) -> None:
            if not self._visible or self._mode != "busy" or self._form is None or self._form.IsDisposed:
                self._stop_timer()
                return
            self._anim_step = (self._anim_step + 1) % 4
            self._form.Invalidate()

        timer.Tick += _on_tick
        self._timer = timer
        # keep reference alongside form handlers
        self._handlers = (*self._handlers[:6], _on_tick)
        timer.Start()

    def _ensure_form(self) -> Any:
        if self._form is not None and not self._form.IsDisposed:
            return self._form

        import clr  # type: ignore

        clr.AddReference("System.Windows.Forms")
        clr.AddReference("System.Drawing")
        import System.Drawing as Drawing  # type: ignore
        import System.Reflection as Reflection  # type: ignore
        import System.Windows.Forms as WF  # type: ignore

        form = WF.Form()
        form.FormBorderStyle = getattr(WF.FormBorderStyle, "None")
        form.ShowInTaskbar = False
        form.TopMost = True
        form.StartPosition = WF.FormStartPosition.Manual
        form.KeyPreview = True
        form.BackColor = Drawing.ColorTranslator.FromHtml("#141923")

        try:
            prop = form.GetType().GetProperty(
                "DoubleBuffered",
                Reflection.BindingFlags.Instance | Reflection.BindingFlags.NonPublic,
            )
            if prop is not None:
                prop.SetValue(form, True, None)
        except Exception:
            pass

        def _on_paint(_sender: Any, e: Any) -> None:
            try:
                self._paint(e.Graphics)
            except Exception:
                log.exception("FloatingSelectionTooltip paint failed")

        def _on_mouse_move(_sender: Any, e: Any) -> None:
            idx = self._hit_test(int(e.X), int(e.Y))
            if idx != self._hover_idx:
                self._hover_idx = idx
                form.Cursor = WF.Cursors.Hand if idx >= 0 else WF.Cursors.Default
                form.Invalidate()

        def _on_mouse_leave(_sender: Any, _e: Any) -> None:
            if self._hover_idx != -1:
                self._hover_idx = -1
                form.Cursor = WF.Cursors.Default
                form.Invalidate()

        def _on_mouse_down(_sender: Any, e: Any) -> None:
            if e.Button != WF.MouseButtons.Left:
                return
            idx = self._hit_test(int(e.X), int(e.Y))
            if idx >= 0:
                self._trigger_item(self._rects[idx][4])

        def _on_key_down(_sender: Any, e: Any) -> None:
            code = int(e.KeyCode)
            if e.KeyCode == WF.Keys.Escape:
                if self._mode == "busy" and self._on_cancel_busy:
                    self._on_cancel_busy()
                self._hide_on_ui_thread(restore_prev=True)
                return
            if self._mode != "actions":
                return
            num = -1
            if 49 <= code <= 57:  # D1..D9
                num = code - 49
            elif 97 <= code <= 105:  # NumPad1..NumPad9
                num = code - 97
            if num >= 0:
                action_items = [it for it in self._items if it["kind"] == "action"]
                if num < len(action_items):
                    self._trigger_item(action_items[num])

        def _on_deactivate(_sender: Any, _e: Any) -> None:
            if not self._visible or self._mode == "busy":
                return
            shown_at = self._shown_at

            def _check_blur() -> None:
                remaining = 0.22 - (time.monotonic() - shown_at)
                if remaining > 0:
                    time.sleep(remaining)
                else:
                    time.sleep(0.05)
                if not self._visible or self._mode == "busy" or self._shown_at != shown_at:
                    return
                tip_hwnd = 0
                try:
                    if self._form is not None and not self._form.IsDisposed:
                        tip_hwnd = int(self._form.Handle.ToInt64())
                except Exception:
                    pass
                fg_hwnd, fg_pid = get_foreground_info()
                if tip_hwnd and fg_hwnd == tip_hwnd:
                    return
                if fg_hwnd and self._should_ignore_blur is not None:
                    try:
                        ignore = bool(self._should_ignore_blur(fg_hwnd, fg_pid))
                    except Exception:
                        ignore = False
                    if ignore:
                        log.info("tooltip ignored blur: transient focus thief (pid=%s)", fg_pid)
                        if tip_hwnd and self._visible:
                            force_foreground("", always_on_top=True, hwnd=tip_hwnd)
                        return
                self.hide(restore_prev=False)

            threading.Thread(target=_check_blur, daemon=True, name="TooltipBlurCheck").start()

        form.Paint += _on_paint
        form.MouseMove += _on_mouse_move
        form.MouseLeave += _on_mouse_leave
        form.MouseDown += _on_mouse_down
        form.KeyDown += _on_key_down
        form.Deactivate += _on_deactivate

        box = WF.TextBox()
        box.Multiline = True
        box.ReadOnly = True
        box.WordWrap = True
        box.BorderStyle = getattr(WF.BorderStyle, "None")
        box.ScrollBars = getattr(WF.ScrollBars, "None")
        box.TabStop = False
        box.Visible = False
        form.Controls.Add(box)
        self._result_box = box

        self._handlers = (
            _on_paint,
            _on_mouse_move,
            _on_mouse_leave,
            _on_mouse_down,
            _on_key_down,
            _on_deactivate,
        )
        self._form = form
        return form

    def _hit_test(self, x: int, y: int) -> int:
        for i, (rx, ry, rw, rh, item) in enumerate(self._rects):
            if item.get("clickable", True) and rx <= x <= rx + rw and ry <= y <= ry + rh:
                return i
        return -1

    def _trigger_item(self, item: dict[str, Any]) -> None:
        text = self._text
        kind = item["kind"]
        if kind == "cancel":
            if self._on_cancel_busy:
                self._on_cancel_busy()
            self._hide_on_ui_thread(restore_prev=True)
            return
        if kind == "close":
            self._hide_on_ui_thread(restore_prev=True)
            return
        if kind == "copy":
            if self._on_copy_result:
                self._on_copy_result(self._result_text)
            item["label"] = "已複製"
            item["copied"] = True
            token = object()
            item["copied_token"] = token
            if self._form is not None and not self._form.IsDisposed:
                self._form.Invalidate()

            def _revert() -> None:
                time.sleep(1.5)
                form = self._form
                if item.get("copied_token") is not token or form is None or form.IsDisposed:
                    return
                try:
                    from System import Action  # type: ignore

                    def _ui() -> None:
                        if item.get("copied_token") is token:
                            item["label"] = "複製"
                            item["copied"] = False
                            if self._form is not None and not self._form.IsDisposed:
                                self._form.Invalidate()

                    form.BeginInvoke(Action(_ui))
                except Exception:
                    pass

            threading.Thread(target=_revert, daemon=True, name="TooltipCopiedRevert").start()
            return
        if kind == "paste":
            result = self._result_text
            self._hide_on_ui_thread(restore_prev=False)
            if self._on_paste_result:
                self._on_paste_result(result)
            return
        if kind == "custom":
            self._hide_on_ui_thread(restore_prev=False)
            self._on_custom(text)
            return
        if kind == "action":
            # Let app decide whether to morph tooltip into inline busy pill (replace mode)
            # or hide tooltip and open Quick Chat (chat mode).
            self._on_select_action(str(item["id"]), text)

    def _hide_on_ui_thread(self, restore_prev: bool = False) -> None:
        self._stop_timer()
        if not self._visible and self._form is not None and not self._form.Visible:
            return
        self._visible = False
        self._hover_idx = -1
        if self._form is not None and not self._form.IsDisposed:
            try:
                self._form.Hide()
            except Exception:
                pass
        if restore_prev:
            self._on_dismiss(True)

    def _resolve_font_families(self) -> tuple[str, str]:
        if self._font_label_family and self._font_mono_family:
            return self._font_label_family, self._font_mono_family

        import System.Drawing.Text as DrawingText  # type: ignore

        installed = {f.Name for f in DrawingText.InstalledFontCollection().Families}

        # With GDI TextRenderer.DrawText (gamma-corrected dark-bg rasterizer),
        # Noto Sans TC Medium renders identically crisp & full-bodied to Chromium WebView2!
        label_candidates = (
            "Noto Sans TC Medium",
            "Noto Sans TC",
            "Microsoft JhengHei UI",
            "Segoe UI Variable Text",
            "Segoe UI",
        )
        mono_candidates = (
            "JetBrainsMono NF",
            "Cascadia Code",
            "Consolas",
        )
        self._font_label_family = next((c for c in label_candidates if c in installed), "Microsoft JhengHei UI")
        self._font_mono_family = next((c for c in mono_candidates if c in installed), "Consolas")
        return self._font_label_family, self._font_mono_family

    def _make_icon_font(self) -> Any | None:
        """12px (DIP) icon font matching the Web UI's 12px Lucide icons, or None when
        neither Segoe Fluent Icons (Win11) nor Segoe MDL2 Assets (Win10) exists."""
        import System.Drawing as Drawing  # type: ignore

        if self._font_icon_family is None:
            import System.Drawing.Text as DrawingText  # type: ignore

            installed = {f.Name for f in DrawingText.InstalledFontCollection().Families}
            self._font_icon_family = next(
                (c for c in ("Segoe Fluent Icons", "Segoe MDL2 Assets") if c in installed), ""
            )
        if not self._font_icon_family:
            return None
        size = float(max(10.0, 12.0 * self._dpi_scale))
        return Drawing.Font(self._font_icon_family, size, Drawing.FontStyle.Regular, Drawing.GraphicsUnit.Pixel)

    def _make_fonts(self) -> tuple[Any, Any, Any]:
        import System.Drawing as Drawing  # type: ignore

        s = self._dpi_scale
        px = Drawing.GraphicsUnit.Pixel
        label_fam, mono_fam = self._resolve_font_families()
        font_label = Drawing.Font(label_fam, float(max(11.0, 13.0 * s)), Drawing.FontStyle.Regular, px)
        font_num = Drawing.Font(mono_fam, float(max(9.5, 11.0 * s)), Drawing.FontStyle.Bold, px)
        font_close = Drawing.Font(label_fam, float(max(12.0, 14.5 * s)), Drawing.FontStyle.Regular, px)
        return font_label, font_num, font_close

    def _measure_text(self, g: Any, text: str, font: Any) -> int:
        import System.Drawing as Drawing  # type: ignore
        import System.Windows.Forms as WF  # type: ignore

        flags = WF.TextFormatFlags.NoPrefix | WF.TextFormatFlags.NoPadding | WF.TextFormatFlags.SingleLine
        sz = WF.TextRenderer.MeasureText(g, text, font, Drawing.Size(10000, 100), flags)
        return int(sz.Width)

    def _position_and_show(self, total_w: int, total_h: int) -> None:
        import System.Drawing as Drawing  # type: ignore

        form = self._ensure_form()
        scale = self._dpi_scale

        def sc(v: float) -> int:
            return max(1, int(round(v * scale)))

        work_left = int(self._anchor.get("workLeft", 0))
        work_top = int(self._anchor.get("workTop", 0))
        work_right = int(self._anchor.get("workRight", 1920))
        work_bottom = int(self._anchor.get("workBottom", 1080))
        ax = int(self._anchor.get("x", work_left + (work_right - work_left) // 2))
        atop = int(self._anchor.get("top", work_top + 120))
        abottom = int(self._anchor.get("bottom", atop + 24))
        margin = sc(10)

        pos_x = ax - total_w // 2
        pos_x = max(work_left + sc(8), min(pos_x, work_right - total_w - sc(8)))

        pos_y = atop - total_h - margin
        if pos_y < work_top + sc(8):
            pos_y = abottom + margin
        pos_y = max(work_top + sc(8), min(pos_y, work_bottom - total_h - sc(8)))

        form.BackColor = Drawing.ColorTranslator.FromHtml(self._palette["bg"])
        form.Size = Drawing.Size(int(total_w), int(total_h))
        form.Location = Drawing.Point(int(pos_x), int(pos_y))
        self._shown_at = time.monotonic()
        self._visible = True
        form.Show()
        form.Refresh()

        try:
            hwnd = int(form.Handle.ToInt64())
            apply_window_chrome(hwnd, dark=not bool(self._palette["light"]))
            force_foreground("", always_on_top=True, hwnd=hwnd)
        except Exception:
            pass

    def _set_result_box_visible(self, visible: bool) -> None:
        box = self._result_box
        if box is not None and not box.IsDisposed:
            box.Visible = visible

    def _show_status_on_ui_thread(self, mode: str, text: str) -> None:
        import System.Drawing as Drawing  # type: ignore

        self._ensure_form()
        self._set_result_box_visible(False)
        self._mode = mode
        self._status_text = text
        self._anim_step = 0
        scale = self._dpi_scale

        def sc(v: float) -> int:
            return max(1, int(round(v * scale)))

        pad_x = sc(10)
        pad_y = sc(6)
        btn_h = sc(28)
        dot_space = sc(18)

        font_label, font_num, font_close = self._make_fonts()
        bmp_tmp = Drawing.Bitmap(1, 1)
        g = Drawing.Graphics.FromImage(bmp_tmp)
        try:
            text_w = self._measure_text(g, text + "...", font_label) + sc(6)
            btn_label = "取消 Esc" if mode == "busy" else "關閉"
            cancel_w = self._measure_text(g, btn_label, font_label) + sc(18)
        finally:
            g.Dispose()
            bmp_tmp.Dispose()
            font_label.Dispose()
            font_num.Dispose()
            font_close.Dispose()

        status_w = dot_space + text_w
        gap = sc(10)
        self._rects = [
            (pad_x, pad_y, status_w, btn_h, {"kind": "status", "label": text, "clickable": False}),
            (
                pad_x + status_w + gap,
                pad_y,
                cancel_w,
                btn_h,
                {
                    "kind": "cancel" if mode == "busy" else "close",
                    "label": btn_label,
                    "clickable": True,
                },
            ),
        ]
        self._hover_idx = -1
        total_w = pad_x + status_w + gap + cancel_w + pad_x
        total_h = btn_h + pad_y * 2

        if mode == "busy":
            self._start_timer()
        else:
            self._stop_timer()
        self._position_and_show(total_w, total_h)

    def _show_result_on_ui_thread(self, title: str, result: str) -> None:
        import System.Drawing as Drawing  # type: ignore
        import System.Windows.Forms as WF  # type: ignore

        self._stop_timer()
        self._ensure_form()
        self._mode = "result"
        self._status_text = title
        self._result_text = result
        scale = self._dpi_scale

        def sc(v: float) -> int:
            return max(1, int(round(v * scale)))

        work_left = int(self._anchor.get("workLeft", 0))
        work_top = int(self._anchor.get("workTop", 0))
        work_right = int(self._anchor.get("workRight", 1920))
        work_bottom = int(self._anchor.get("workBottom", 1080))

        pad = sc(8)
        gap = sc(6)
        btn_gap = sc(2)
        btn_h = sc(26)
        body_pad = sc(9)
        min_w = sc(300)
        max_w = min(sc(460), (work_right - work_left) - sc(24))
        max_body_h = max(sc(80), min(sc(320), int((work_bottom - work_top) * 0.5)))

        font_label, font_num, font_close = self._make_fonts()
        bmp_tmp = Drawing.Bitmap(1, 1)
        g = Drawing.Graphics.FromImage(bmp_tmp)
        try:
            title_w = self._measure_text(g, title, font_label) + sc(22)
            # Same anatomy as the Web UI .act-btn: 9px side padding, 12px icon, 5px gap.
            icon_w = sc(12) + sc(5)
            copy_w = self._measure_text(g, "已複製", font_label) + icon_w + sc(18)
            paste_w = self._measure_text(g, "貼回", font_label) + icon_w + sc(18)
            close_w = sc(26)
            header_w = pad + title_w + gap + copy_w + btn_gap + paste_w + btn_gap + close_w + pad
            one_line_w = self._measure_text(g, result.replace("\n", " "), font_label)
            total_w = max(min_w, min(max_w, max(header_w, one_line_w + 2 * (pad + body_pad))))
            inner_w = total_w - 2 * (pad + body_pad)
            flags = (
                WF.TextFormatFlags.WordBreak
                | WF.TextFormatFlags.TextBoxControl
                | WF.TextFormatFlags.NoPrefix
            )
            text_sz = WF.TextRenderer.MeasureText(g, result, font_label, Drawing.Size(int(inner_w), 100000), flags)
            text_h = int(text_sz.Height) + sc(4)
        finally:
            g.Dispose()
            bmp_tmp.Dispose()
            font_num.Dispose()
            font_close.Dispose()

        overflow = text_h > max_body_h
        body_h = min(text_h, max_body_h)
        header_y = pad
        body_y = header_y + btn_h + gap
        total_h = body_y + body_h + 2 * body_pad + pad

        right = total_w - pad
        close_x = right - close_w
        paste_x = close_x - btn_gap - paste_w
        copy_x = paste_x - btn_gap - copy_w
        self._rects = [
            (pad, header_y, max(sc(40), copy_x - gap - pad), btn_h, {"kind": "status", "label": title, "clickable": False}),
            (copy_x, header_y, copy_w, btn_h, {"kind": "copy", "label": "複製", "icon": "copy", "clickable": True}),
            (paste_x, header_y, paste_w, btn_h, {"kind": "paste", "label": "貼回", "icon": "paste", "clickable": True}),
            (close_x, header_y, close_w, btn_h, {"kind": "close", "label": "×", "clickable": True}),
            (pad, body_y, total_w - 2 * pad, body_h + 2 * body_pad, {"kind": "body", "label": "", "clickable": False}),
        ]
        self._hover_idx = -1

        box = self._result_box
        if box is not None and not box.IsDisposed:
            pal = self._palette
            old_font = self._result_font
            box.Font = font_label
            self._result_font = font_label
            if old_font is not None:
                try:
                    old_font.Dispose()
                except Exception:
                    pass
            box.BackColor = Drawing.ColorTranslator.FromHtml(pal["elevated"])
            box.ForeColor = Drawing.ColorTranslator.FromHtml(pal["text"])
            box.ScrollBars = WF.ScrollBars.Vertical if overflow else getattr(WF.ScrollBars, "None")
            box.Text = result.replace("\r\n", "\n").replace("\n", "\r\n")
            box.Location = Drawing.Point(int(pad + body_pad), int(body_y + body_pad))
            box.Size = Drawing.Size(int(total_w - 2 * (pad + body_pad)), int(body_h))
            box.SelectionStart = 0
            box.SelectionLength = 0
            box.Visible = True
        else:
            font_label.Dispose()

        self._position_and_show(int(total_w), int(total_h))

    def _show_on_ui_thread(
        self,
        text: str,
        actions: list[dict[str, Any]],
        anchor: dict[str, int],
        skin_id: str,
        ui_zoom: int = 100,
    ) -> None:
        import System.Drawing as Drawing  # type: ignore

        self._stop_timer()
        self._ensure_form()
        self._set_result_box_visible(False)
        self._mode = "actions"
        self._text = text
        self._anchor = dict(anchor)
        self._palette = SKIN_PALETTES.get(skin_id, SKIN_PALETTES["midnight"])
        dpi = max(96, int(anchor.get("dpi", 96)))
        zoom_factor = max(0.7, min(1.5, float(ui_zoom) / 100.0))
        scale = (dpi / 96.0) * zoom_factor
        self._dpi_scale = scale

        def sc(v: float) -> int:
            return max(1, int(round(v * scale)))

        items: list[dict[str, Any]] = []
        for idx, act in enumerate(actions[:9]):
            items.append(
                {
                    "kind": "action",
                    "id": str(act.get("id", "")),
                    "num": str(idx + 1),
                    "label": str(act.get("name", "")).strip() or f"動作 {idx + 1}",
                    "clickable": True,
                }
            )
        items.append({"kind": "custom", "id": "__custom__", "num": "", "label": "自訂…", "clickable": True})
        items.append({"kind": "close", "id": "__close__", "num": "", "label": "×", "clickable": True})
        self._items = items

        work_left = int(anchor.get("workLeft", 0))
        work_right = int(anchor.get("workRight", 1920))
        max_bar_w = max(sc(340), (work_right - work_left) - sc(24))

        pad_x = sc(7)
        pad_y = sc(6)
        gap_x = sc(5)
        gap_y = sc(5)
        btn_h = sc(30)
        badge_w = sc(18)

        font_label, font_num, font_close = self._make_fonts()
        bmp_tmp = Drawing.Bitmap(1, 1)
        g = Drawing.Graphics.FromImage(bmp_tmp)
        try:
            widths: list[int] = []
            for it in items:
                if it["kind"] == "close":
                    widths.append(sc(26))
                    continue
                text_w = self._measure_text(g, it["label"], font_label)
                if it["num"]:
                    w = sc(7) + badge_w + sc(6) + text_w + sc(10)
                else:
                    w = sc(10) + text_w + sc(10)
                widths.append(w)
        finally:
            g.Dispose()
            bmp_tmp.Dispose()
            font_label.Dispose()
            font_num.Dispose()
            font_close.Dispose()

        rects: list[tuple[int, int, int, int, dict[str, Any]]] = []
        cur_x = pad_x
        cur_y = pad_y
        max_row_right = pad_x
        for it, bw in zip(items, widths):
            if cur_x > pad_x and cur_x + bw + pad_x > max_bar_w:
                cur_x = pad_x
                cur_y += btn_h + gap_y
            rects.append((cur_x, cur_y, bw, btn_h, it))
            cur_x += bw + gap_x
            max_row_right = max(max_row_right, cur_x - gap_x)

        total_w = max_row_right + pad_x
        total_h = cur_y + btn_h + pad_y
        self._rects = rects
        self._hover_idx = -1
        self._position_and_show(total_w, total_h)

    def _paint(self, g: Any) -> None:
        import System.Drawing as Drawing  # type: ignore
        import System.Drawing.Drawing2D as Drawing2D  # type: ignore
        import System.Windows.Forms as WF  # type: ignore

        g.SmoothingMode = Drawing2D.SmoothingMode.AntiAlias

        pal = self._palette
        scale = self._dpi_scale

        def sc(v: float) -> float:
            return v * scale

        def make_round_path(x: float, y: float, w: float, h: float, r: float) -> Any:
            p = Drawing2D.GraphicsPath()
            d = min(r * 2.0, w, h)
            p.AddArc(x, y, d, d, 180, 90)
            p.AddArc(x + w - d, y, d, d, 270, 90)
            p.AddArc(x + w - d, y + h - d, d, d, 0, 90)
            p.AddArc(x, y + h - d, d, d, 90, 90)
            p.CloseFigure()
            return p

        c_bg = Drawing.ColorTranslator.FromHtml(pal["bg"])
        c_elev = Drawing.ColorTranslator.FromHtml(pal["elevated"])
        c_hover = Drawing.ColorTranslator.FromHtml(pal["hover"])
        c_border = Drawing.ColorTranslator.FromHtml(pal["border"])
        c_text = Drawing.ColorTranslator.FromHtml(pal["text"])
        c_muted = Drawing.ColorTranslator.FromHtml(pal["muted"])
        c_accent = Drawing.ColorTranslator.FromHtml(pal["accent"])
        c_accent_bg = Drawing.ColorTranslator.FromHtml(pal["accent_bg"])
        c_danger = Drawing.ColorTranslator.FromHtml(pal.get("danger", "#F87171"))
        c_success = Drawing.ColorTranslator.FromHtml(
            pal.get("success", SUCCESS_LIGHT if pal.get("light") else SUCCESS_DARK)
        )

        g.Clear(c_bg)

        fw = self._form.ClientSize.Width
        fh = self._form.ClientSize.Height
        pen_outer = Drawing.Pen(c_border, float(max(1.0, sc(1.0))))
        g.DrawRectangle(pen_outer, 0, 0, fw - 1, fh - 1)
        pen_outer.Dispose()

        font_label, font_num, font_close = self._make_fonts()
        font_icon = self._make_icon_font()
        flags_left = (
            WF.TextFormatFlags.VerticalCenter
            | WF.TextFormatFlags.Left
            | WF.TextFormatFlags.NoPrefix
            | WF.TextFormatFlags.NoPadding
            | WF.TextFormatFlags.SingleLine
        )
        flags_center = (
            WF.TextFormatFlags.VerticalCenter
            | WF.TextFormatFlags.HorizontalCenter
            | WF.TextFormatFlags.NoPrefix
            | WF.TextFormatFlags.NoPadding
            | WF.TextFormatFlags.SingleLine
        )

        try:
            for idx, (rx, ry, rw, rh, it) in enumerate(self._rects):
                hovered = idx == self._hover_idx
                kind = it["kind"]

                if kind == "status":
                    dot_d = max(6, int(round(sc(7))))
                    dot_x = int(rx + sc(2))
                    dot_y = int(ry + (rh - dot_d) / 2)
                    dot_col = c_danger if self._mode == "error" else c_accent
                    br_dot = Drawing.SolidBrush(dot_col)
                    g.FillEllipse(br_dot, dot_x, dot_y, dot_d, dot_d)
                    br_dot.Dispose()

                    dots = "." * ((self._anim_step % 3) + 1) if self._mode == "busy" else ""
                    txt_rect = Drawing.Rectangle(int(rx + sc(16)), int(ry), int(rw - sc(14)), int(rh))
                    WF.TextRenderer.DrawText(
                        g,
                        f"{self._status_text}{dots}",
                        font_label,
                        txt_rect,
                        c_danger if self._mode == "error" else c_text,
                        c_bg,
                        flags_left,
                    )
                    continue

                if kind == "body":
                    bpath = make_round_path(float(rx), float(ry), float(rw), float(rh), sc(7.0))
                    br_body = Drawing.SolidBrush(c_elev)
                    g.FillPath(br_body, bpath)
                    br_body.Dispose()
                    pen_body = Drawing.Pen(c_border, float(max(1.0, sc(1.0))))
                    g.DrawPath(pen_body, bpath)
                    pen_body.Dispose()
                    bpath.Dispose()
                    continue

                if kind in ("copy", "paste"):
                    # Ghost action button (Web UI .act-btn.ghost): no fill or border at
                    # rest, accent tint on hover, success colour once copied.
                    copied = bool(it.get("copied"))
                    fill_col = c_accent_bg if hovered else c_bg
                    fg_col = c_success if copied else c_accent if hovered else c_muted
                    if hovered:
                        gpath = make_round_path(float(rx), float(ry), float(rw), float(rh), sc(7.0))
                        br_g = Drawing.SolidBrush(fill_col)
                        g.FillPath(br_g, gpath)
                        br_g.Dispose()
                        gpath.Dispose()
                    label = str(it["label"])
                    label_w = self._measure_text(g, label, font_label)
                    icon_sz = int(round(sc(12)))
                    icon_gap = int(round(sc(5)))
                    content_w = (icon_sz + icon_gap if font_icon is not None else 0) + label_w
                    cx = int(round(rx + (rw - content_w) / 2.0))
                    if font_icon is not None:
                        glyph = ICON_GLYPHS["check" if copied else str(it.get("icon", "copy"))]
                        WF.TextRenderer.DrawText(
                            g,
                            glyph,
                            font_icon,
                            Drawing.Rectangle(cx, int(ry), icon_sz, int(rh)),
                            fg_col,
                            fill_col,
                            flags_center,
                        )
                        cx += icon_sz + icon_gap
                    WF.TextRenderer.DrawText(
                        g,
                        label,
                        font_label,
                        Drawing.Rectangle(cx, int(ry), max(1, label_w + int(sc(2))), int(rh)),
                        fg_col,
                        fill_col,
                        flags_left,
                    )
                    continue

                if kind == "close":
                    fill_col = c_hover if hovered else c_bg
                    txt_col = c_text if hovered else c_muted
                elif kind in ("custom", "cancel"):
                    fill_col = c_accent_bg if hovered else c_elev if kind == "cancel" else c_bg
                    txt_col = c_accent if hovered else c_muted
                else:
                    fill_col = c_accent_bg if hovered else c_elev
                    txt_col = c_accent if hovered else c_text

                path = make_round_path(float(rx), float(ry), float(rw), float(rh), sc(7.0))
                brush_fill = Drawing.SolidBrush(fill_col)
                g.FillPath(brush_fill, path)
                brush_fill.Dispose()

                if kind in ("action", "cancel") or hovered:
                    pen_btn = Drawing.Pen(c_accent if hovered else c_border, float(max(1.0, sc(1.0))))
                    g.DrawPath(pen_btn, path)
                    pen_btn.Dispose()
                path.Dispose()

                if kind == "close":
                    WF.TextRenderer.DrawText(
                        g,
                        "×",
                        font_close,
                        Drawing.Rectangle(int(rx), int(ry), int(rw), int(rh)),
                        txt_col,
                        fill_col,
                        flags_center,
                    )
                elif it.get("num"):
                    bx = int(round(rx + sc(6)))
                    bw = int(round(sc(18)))
                    bh = int(round(sc(18)))
                    by = int(round(ry + (rh - bh) / 2.0))
                    badge_bg = c_accent if hovered else c_bg
                    bpath = make_round_path(float(bx), float(by), float(bw), float(bh), sc(4.5))
                    br_b = Drawing.SolidBrush(badge_bg)
                    g.FillPath(br_b, bpath)
                    br_b.Dispose()
                    bpath.Dispose()

                    num_col = c_bg if hovered else c_accent
                    WF.TextRenderer.DrawText(
                        g,
                        str(it["num"]),
                        font_num,
                        Drawing.Rectangle(bx, by, bw, bh),
                        num_col,
                        badge_bg,
                        flags_center,
                    )

                    tx = bx + bw + int(round(sc(6)))
                    WF.TextRenderer.DrawText(
                        g,
                        str(it["label"]),
                        font_label,
                        Drawing.Rectangle(tx, int(ry), max(1, int(rx + rw - tx - sc(2))), int(rh)),
                        txt_col,
                        fill_col,
                        flags_left,
                    )
                else:
                    WF.TextRenderer.DrawText(
                        g,
                        str(it["label"]),
                        font_label,
                        Drawing.Rectangle(int(rx), int(ry), int(rw), int(rh)),
                        txt_col,
                        fill_col,
                        flags_center,
                    )
        finally:
            font_label.Dispose()
            font_num.Dispose()
            font_close.Dispose()
            if font_icon is not None:
                font_icon.Dispose()
