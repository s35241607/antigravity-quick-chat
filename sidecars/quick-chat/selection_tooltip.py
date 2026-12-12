from __future__ import annotations

import ctypes
import functools
import logging
import threading
import time
from ctypes import wintypes
from typing import Any, Callable

from hotkey import apply_window_chrome, force_foreground, get_foreground_info

log = logging.getLogger("quick-chat")

# Private user32 instance (never mutate the shared ctypes.windll one pywebview uses).
_user32 = ctypes.WinDLL("user32", use_last_error=True)
_user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
_user32.ShowWindow.restype = wintypes.BOOL
_user32.SetWindowPos.argtypes = [
    wintypes.HWND, ctypes.c_ssize_t, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_uint,
]
_user32.SetWindowPos.restype = wintypes.BOOL
_user32.SystemParametersInfoW.argtypes = [wintypes.UINT, wintypes.UINT, ctypes.c_void_p, wintypes.UINT]
_user32.SystemParametersInfoW.restype = wintypes.BOOL
SW_SHOWNOACTIVATE = 4
SPI_GETCLIENTAREAANIMATION = 0x1042

try:
    _winmm = ctypes.WinDLL("winmm")
    _winmm.timeBeginPeriod.argtypes = [wintypes.UINT]
    _winmm.timeBeginPeriod.restype = wintypes.UINT
    _winmm.timeEndPeriod.argtypes = [wintypes.UINT]
    _winmm.timeEndPeriod.restype = wintypes.UINT
except OSError:  # pragma: no cover - winmm is always present on Windows
    _winmm = None
HWND_TOPMOST = -1
SWP_NOSIZE = 0x0001
SWP_NOMOVE = 0x0002
SWP_NOACTIVATE = 0x0010
SWP_SHOWWINDOW = 0x0040

# Segoe Fluent Icons / MDL2 glyphs for the result-mode action buttons (same icons
# as the Web UI's Lucide Copy / ClipboardPaste / Check).
ICON_GLYPHS = {
    "copy": "",
    "paste": "",
    "check": "",
    "retry": "",
    "switch": "",
    "expand": "",
    "collapse": "",
    "continue": "",
    "warn": "",
}
# Header / footer buttons drawn as ghost buttons (Web UI .act-btn.ghost).
GHOST_KINDS = ("copy", "paste", "retry", "switch", "orig", "continue")
# ~60 fps while a run is in flight. Only the small animated areas (status dot,
# elapsed counter, progress bar) are invalidated each tick, see _anim_dirty_rects.
ANIM_INTERVAL_MS = 15
BAR_PERIOD_S = 1.4
SUCCESS_DARK = "#34D399"
SUCCESS_LIGHT = "#059669"

# Motion (DESIGN.md "Motion"): the toolbar follows the page's level (resolve_motion).
#   full    - the window fades in while rising out of the selection, the action chips
#             appear one after another (SelectionActionBar.vue does the same), hover
#             colours fade, a confirmation toast fades out;
#   reduced - fades only (window, hover, toast);
#   off     - everything instant.
# The frame timer runs only while one of these plays (nothing runs at rest).
ENTER_S = 0.18  # rise at full motion (the page's --dur-base)
FADE_S = 0.12  # window fade (--dur-fast)
RISE_DIP = 6.0  # how far the window travels while it appears
HOVER_S = 0.12  # hover colour fade (--dur-fast)
CHIP_S = 0.18  # one chip appearing
CHIP_LEAD_S = 0.06  # before the first chip
CHIP_STAGGER_S = 0.024  # between two chips
CHIP_RISE_DIP = 4.0
TOAST_OUT_S = 0.16  # a confirmation toast fades out instead of vanishing


def resolve_motion(level: object, theme: str, system_reduced: bool) -> str:
    """The level the toolbar runs at: utils/motion.ts resolveMotion(), for the native side.
    The Windows "Animation effects" switch and the contrast theme lower full to reduced."""
    if level == "off":
        return "off"
    if level == "reduced" or system_reduced or theme == "contrast":
        return "reduced"
    return "full"


def system_reduced_motion() -> bool:
    """True when Windows "Animation effects" is off (the page's prefers-reduced-motion)."""
    enabled = wintypes.BOOL(1)
    try:
        ok = _user32.SystemParametersInfoW(SPI_GETCLIENTAREAANIMATION, 0, ctypes.byref(enabled), 0)
    except Exception:
        return False
    return bool(ok) and not enabled.value


def ease_out_cubic(t: float) -> float:
    t = min(1.0, max(0.0, t))
    return 1.0 - (1.0 - t) ** 3


def mix_rgb(a: tuple[int, int, int], b: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    """The colour `t` of the way from `a` to `b` (t clamped to 0..1)."""
    t = min(1.0, max(0.0, t))
    return (
        int(round(a[0] + (b[0] - a[0]) * t)),
        int(round(a[1] + (b[1] - a[1]) * t)),
        int(round(a[2] + (b[2] - a[2]) * t)),
    )


def chip_progress(order: int, elapsed: float) -> float:
    """0..1: how far chip number `order` (0-based) has appeared, `elapsed` seconds after
    the toolbar opened at full motion. Chips after the ninth share the ninth's delay."""
    start = CHIP_LEAD_S + min(max(order, 0), 8) * CHIP_STAGGER_S
    return min(1.0, max(0.0, (elapsed - start) / CHIP_S))


def chips_duration(count: int) -> float:
    """Seconds until the last of `count` chips has fully appeared."""
    return CHIP_LEAD_S + min(max(count - 1, 0), 8) * CHIP_STAGGER_S + CHIP_S


def _mix_color(a: Any, b: Any, t: float) -> Any:
    """System.Drawing.Color between `a` and `b`; `a` / `b` themselves at the ends, so a
    settled frame paints exactly the cached colours."""
    if t <= 0.0:
        return a
    if t >= 1.0:
        return b
    import System.Drawing as Drawing  # type: ignore

    r, g, bl = mix_rgb((int(a.R), int(a.G), int(a.B)), (int(b.R), int(b.G), int(b.B)), t)
    return Drawing.Color.FromArgb(r, g, bl)


def _item_key(item: dict[str, Any]) -> tuple[str, str]:
    """Stable identity of a toolbar button across re-layouts (a streamed result card is
    laid out again many times a second; its hover fade must not restart)."""
    return (str(item.get("kind", "")), str(item.get("id", "")))


def _guarded(handler: Any) -> Any:
    """Wrap a CLR event handler: a Python exception escaping into WinForms surfaces as
    an unhandled .NET exception on the UI thread and can take the whole app down."""

    @functools.wraps(handler)
    def _wrapper(sender: Any, e: Any) -> None:
        try:
            handler(sender, e)
        except Exception:
            log.exception("tooltip handler %s failed", handler.__name__)

    return _wrapper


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
    "oled": {
        "bg": "#0A0A0A",
        "elevated": "#141414",
        "hover": "#202020",
        "border": "#2E2E2E",
        "text": "#F5F5F5",
        "muted": "#9A9A9A",
        "accent": "#F0F0F0",
        "accent_bg": "#262626",
        "danger": "#F87171",
        "light": False,
    },
    "terminal": {
        "bg": "#071009",
        "elevated": "#0C190F",
        "hover": "#13261A",
        "border": "#1F4A22",
        "text": "#B9F6A8",
        "muted": "#6FB85C",
        "accent": "#4AF626",
        "accent_bg": "#123A12",
        "danger": "#FF5F56",
        "success": "#4AF626",
        "light": False,
    },
    "wine": {
        "bg": "#1B0E12",
        "elevated": "#26141A",
        "hover": "#351C25",
        "border": "#4A2733",
        "text": "#F8ECEA",
        "muted": "#BE97A0",
        "accent": "#F43F5E",
        "accent_bg": "#3D1520",
        "danger": "#FB7185",
        "light": False,
    },
    "paper": {
        "bg": "#FAF8F3",
        "elevated": "#ECE6DA",
        "hover": "#E2DACB",
        "border": "#CFC5B4",
        "text": "#1F1C18",
        "muted": "#6E655B",
        "accent": "#B42318",
        "accent_bg": "#F3DCD6",
        "danger": "#B91C1C",
        "success": "#15803D",
        "light": True,
    },
    "contrast": {
        "bg": "#FFFFFF",
        "elevated": "#F1F1F1",
        "hover": "#E2E2E2",
        "border": "#000000",
        "text": "#000000",
        "muted": "#3D3D3D",
        "accent": "#0039B3",
        "accent_bg": "#DCE4F7",
        "danger": "#B00020",
        "success": "#006B2E",
        "light": True,
    },
    "morandi": {
        "bg": "#F7F5F2",
        "elevated": "#E7E2DC",
        "hover": "#DCD5CD",
        "border": "#CBC2B9",
        "text": "#3A3633",
        "muted": "#7D756E",
        "accent": "#566985",
        "accent_bg": "#DFE3EA",
        "danger": "#A4474D",
        "success": "#5E8A6C",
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
        on_continue_result: Callable[[str, str, str], None] | None = None,
        get_motion: Callable[[], str] | None = None,
    ) -> None:
        self._get_host_form = get_host_form
        # -> "full" | "reduced" | "off" (resolve_motion of the saved settings), read
        # each time the toolbar appears.
        self._get_motion = get_motion
        # (fg_hwnd, fg_pid) -> True when the new foreground is a transient focus thief
        # (e.g. the console window flashed by a background agy.exe start-up).
        self._should_ignore_blur = should_ignore_blur
        self._on_select_action = on_select_action
        self._on_custom = on_custom
        self._on_dismiss = on_dismiss
        self._on_cancel_busy = on_cancel_busy
        self._on_copy_result = on_copy_result
        self._on_paste_result = on_paste_result
        # (original text, result, action name) -> open the main window to follow up.
        self._on_continue_result = on_continue_result
        self._result_text: str = ""
        self._orig_box: Any = None
        self._orig_expanded: bool = False
        self._streaming: bool = False
        self._result_elapsed: float | None = None
        self._busy_started: float = 0.0
        self._last_actions: list[dict[str, Any]] = []
        self._last_action_id: str = ""
        self._skin_id: str = "midnight"
        self._ui_zoom: int = 100
        self._toast_token: object | None = None
        self._toast_kind: str = "success"
        self._result_box: Any = None
        self._result_font: Any = None
        # Fonts / colours reused by every _paint call (rebuilt on DPI or skin change),
        # so a 60 fps animation does not allocate GDI+ objects per frame.
        self._paint_cache: tuple[Any, ...] | None = None
        self._paint_cache_key: tuple[Any, ...] | None = None
        self._hires_timer = False
        self._anim_rects: list[tuple[int, int, int, int]] = []
        self._anim_collect: list[tuple[int, int, int, int]] = []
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
        # Transient animations (see ENTER_S ...); a start time of 0.0 means "not running".
        self._motion: str = "full"
        self._enter_t0: float = 0.0
        self._enter_dur: float = ENTER_S
        self._enter_rise: int = 0  # px the window starts below (+) / above (-) its place
        self._enter_pos: tuple[int, int] = (0, 0)
        self._chips_t0: float = 0.0
        self._exit_t0: float = 0.0
        self._hover_t: dict[tuple[str, str], float] = {}  # button key -> hover 0..1
        self._hover_last: float = 0.0
        # Set when an opening starts: the first frame timer tick re-bases its clocks.
        self._rebase_clocks: bool = False

    def show(
        self,
        text: str,
        actions: list[dict[str, Any]],
        anchor: dict[str, int],
        skin_id: str = "midnight",
        ui_zoom: int = 100,
    ) -> bool:
        def _ui_show() -> None:
            # A fresh selection: collapse the original-text panel again.
            self._orig_expanded = False
            self._result_elapsed = None
            self._show_on_ui_thread(text, actions, anchor, skin_id, ui_zoom)

        return self._post(_ui_show, "show")

    def _post(self, fn: Callable[[], None], what: str) -> bool:
        """Run `fn` on the WinForms UI thread (inline when already there). Returns
        False when there is no host window or the hand-off failed."""
        host = self._get_host_form()
        if host is None:
            return False
        try:
            if host.InvokeRequired:
                from System import Action  # type: ignore

                host.BeginInvoke(Action(fn))
            else:
                fn()
            return True
        except Exception:
            log.exception("FloatingSelectionTooltip.%s failed", what)
            return False

    def show_busy(self, action_name: str) -> None:
        self._post(
            lambda: self._show_status_on_ui_thread("busy", f"正在執行「{action_name}」"),
            "show_busy",
        )

    def show_error(self, message: str) -> None:
        short = (message or "執行失敗").splitlines()[0][:64]
        self._post(lambda: self._show_status_on_ui_thread("error", short), "show_error")

    def show_result(
        self, title: str, result: str, streaming: bool = False, elapsed: float | None = None
    ) -> None:
        """Show an AI result (e.g. translation of read-only text) inside the tooltip,
        with Copy / Paste / Close in the header and Retry / Switch action / Original /
        Continue in the footer, instead of replacing the selection. ``streaming`` marks
        a partial answer that is still being written."""
        self._post(
            lambda: self._show_result_on_ui_thread(title, result, streaming, elapsed),
            "show_result",
        )

    def show_toast(self, message: str, kind: str = "success", duration: float = 1.6) -> None:
        """Briefly show a small confirmation pill near the selection WITHOUT taking
        focus (the target app keeps focus so Ctrl+Z still undoes the replacement)."""
        host = self._get_host_form()
        if host is None:
            return
        token = object()
        try:
            from System import Action  # type: ignore

            def _ui_toast() -> None:
                self._toast_token = token
                self._toast_kind = kind
                self._show_status_on_ui_thread("toast", message)

            def _ui_expire() -> None:
                if self._mode == "toast" and self._toast_token is token:
                    if self._motion == "off" or not self._visible:
                        self._hide_on_ui_thread(restore_prev=False)
                        return
                    # Fade out; the frame timer hides it at the end. Any new show
                    # cancels this (_reset_transients).
                    self._enter_t0 = 0.0
                    self._exit_t0 = time.monotonic()
                    self._sync_timer()

            def _expire_later() -> None:
                time.sleep(duration)
                try:
                    host.BeginInvoke(Action(_ui_expire))
                except Exception:
                    pass

            host.BeginInvoke(Action(_ui_toast))
            threading.Thread(target=_expire_later, daemon=True, name="TooltipToastExpire").start()
        except Exception:
            log.exception("FloatingSelectionTooltip.show_toast failed")

    def hide(self, restore_prev: bool = False) -> None:
        if self._form is not None:
            self._post(lambda: self._hide_on_ui_thread(restore_prev=restore_prev), "hide")

    def dispose(self) -> None:
        if self._form is None:
            return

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

        self._post(_ui_dispose, "dispose")

    def _stop_timer(self) -> None:
        if self._timer is not None:
            try:
                self._timer.Stop()
                self._timer.Dispose()
            except Exception:
                pass
            self._timer = None
        if self._hires_timer and _winmm is not None:
            _winmm.timeEndPeriod(1)
            self._hires_timer = False

    def _start_timer(self) -> None:
        self._stop_timer()
        import System.Windows.Forms as WF  # type: ignore

        import System.Drawing as Drawing  # type: ignore

        timer = WF.Timer()
        timer.Interval = ANIM_INTERVAL_MS
        # The default 15.6 ms system tick makes a 15 ms WinForms timer fire unevenly
        # (alternating ~16 / ~31 ms); 1 ms resolution only while animating.
        if not self._hires_timer and _winmm is not None:
            self._hires_timer = _winmm.timeBeginPeriod(1) == 0

        @_guarded
        def _on_tick(_sender: Any, _e: Any) -> None:
            form = self._form
            if not self._visible or form is None or form.IsDisposed:
                self._stop_timer()
                return
            now = time.monotonic()
            if self._rebase_clocks:
                # An opening starts with the first frame that can reach the screen:
                # showing and activating the window (and the first tick behind it)
                # took ~100 ms in tests, longer than the whole fade, which would then
                # jump straight to its end.
                self._rebase_clocks = False
                first = now - ANIM_INTERVAL_MS / 1000.0
                if self._enter_t0:
                    self._enter_t0 = max(self._enter_t0, first)
                if self._chips_t0:
                    self._chips_t0 = max(self._chips_t0, first)
            # Toast fade-out: hide at the end (that stops this timer too).
            if self._exit_t0:
                p = (now - self._exit_t0) / TOAST_OUT_S
                if p >= 1.0:
                    self._exit_t0 = 0.0
                    self._hide_on_ui_thread(restore_prev=False)
                    return
                form.Opacity = max(0.0, 1.0 - p)
            if self._enter_t0:
                self._apply_enter_frame(now)
            full_repaint = False
            if self._chips_t0:
                full_repaint = True
                if now - self._chips_t0 >= chips_duration(len(self._rects)):
                    self._chips_t0 = 0.0
            dirty = [] if full_repaint else self._step_hover(now)
            if full_repaint:
                self._step_hover(now)
            progress = self._needs_progress()
            if progress:
                self._anim_step = (self._anim_step + 1) % 10000
                # Only the painted chrome animates (dot, elapsed time, progress bar);
                # the result TextBox is a child control and is not repainted by this.
                if not self._anim_rects:
                    full_repaint = True
                else:
                    dirty.extend(self._anim_rects)
            if full_repaint:
                form.Invalidate()
            else:
                for x, y, w, h in dirty:
                    form.Invalidate(Drawing.Rectangle(x, y, w, h))
            if not progress and not self._transients_active():
                self._stop_timer()

        timer.Tick += _on_tick
        self._timer = timer
        # keep reference alongside form handlers
        self._handlers = (*self._handlers[:6], _on_tick)
        timer.Start()

    def _sync_timer(self) -> None:
        """Run the frame timer exactly while something moves: a run in flight (progress
        bar) or a transient animation. Nothing runs at rest."""
        if self._visible and (self._needs_progress() or self._transients_active()):
            if self._timer is None:
                self._start_timer()
        else:
            self._stop_timer()

    def _needs_progress(self) -> bool:
        """A run is in flight: the status dot, elapsed time and progress bar animate."""
        return self._mode == "busy" or (self._mode == "result" and self._streaming)

    def _transients_active(self) -> bool:
        return bool(self._enter_t0 or self._exit_t0 or self._chips_t0 or self._hover_moving())

    def _is_shown(self) -> bool:
        form = self._form
        return bool(self._visible and form is not None and not form.IsDisposed and form.Visible)

    def _current_motion(self) -> str:
        if self._get_motion is None:
            return "full"
        try:
            level = str(self._get_motion())
        except Exception:
            log.exception("tooltip motion level lookup failed")
            return "full"
        return level if level in ("full", "reduced", "off") else "full"

    def _reset_transients(self) -> None:
        """Stop every transient animation where it is and leave the window opaque. The
        caller places the window (or has hidden it: a toast that was fading out is not
        flashed back to full opacity)."""
        self._enter_t0 = 0.0
        self._exit_t0 = 0.0
        self._chips_t0 = 0.0
        self._rebase_clocks = False
        form = self._form
        if form is not None and not form.IsDisposed:
            try:
                if form.Opacity < 1.0:
                    form.Opacity = 1.0
            except Exception:
                pass

    def _start_enter(self, pos: tuple[int, int], above: bool) -> None:
        """First frame of the opening: transparent and a few px toward the selection
        (full); transparent only (reduced); in place and opaque (off)."""
        import System.Drawing as Drawing  # type: ignore

        form = self._form
        x, y = pos
        self._enter_pos = pos
        if self._motion == "off":
            self._enter_t0 = 0.0
            if form.Opacity < 1.0:
                form.Opacity = 1.0
            form.Location = Drawing.Point(int(x), int(y))
            return
        rise = int(round(RISE_DIP * self._dpi_scale)) if self._motion == "full" else 0
        # Above the selection it rises out of it; below the selection it drops out of it.
        self._enter_rise = rise if above else -rise
        self._enter_dur = ENTER_S if self._motion == "full" else FADE_S
        self._enter_t0 = time.monotonic()
        self._rebase_clocks = True
        form.Opacity = 0.0
        form.Location = Drawing.Point(int(x), int(y + self._enter_rise))

    def _apply_enter_frame(self, now: float) -> None:
        import System.Drawing as Drawing  # type: ignore

        form = self._form
        x, y = self._enter_pos
        elapsed = now - self._enter_t0
        if elapsed >= self._enter_dur:
            self._enter_t0 = 0.0
            form.Opacity = 1.0  # leaves the layered style: a plain window again
            if self._enter_rise:
                form.Location = Drawing.Point(int(x), int(y))
            return
        form.Opacity = ease_out_cubic(elapsed / FADE_S)
        if self._enter_rise:
            offset = int(round(self._enter_rise * (1.0 - ease_out_cubic(elapsed / self._enter_dur))))
            form.Location = Drawing.Point(int(x), int(y + offset))

    def _hover_key(self) -> tuple[str, str] | None:
        if 0 <= self._hover_idx < len(self._rects):
            return _item_key(self._rects[self._hover_idx][4])
        return None

    def _hover_moving(self) -> bool:
        if self._motion == "off":
            return False
        target = self._hover_key()
        if target is not None and self._hover_t.get(target, 0.0) < 1.0:
            return True
        return any(v > 0.0 for k, v in self._hover_t.items() if k != target)

    def _step_hover(self, now: float) -> list[tuple[int, int, int, int]]:
        """Move every button's hover level toward its goal; the rects to repaint."""
        if self._motion == "off" or not self._hover_moving():
            self._hover_last = 0.0
            return []
        dt = (now - self._hover_last) if self._hover_last else ANIM_INTERVAL_MS / 1000.0
        self._hover_last = now
        step = max(0.0, dt) / HOVER_S
        target = self._hover_key()
        if target is not None:
            self._hover_t.setdefault(target, 0.0)
        changed: set[tuple[str, str]] = set()
        for key, value in list(self._hover_t.items()):
            goal = 1.0 if key == target else 0.0
            if value == goal:
                continue
            value = min(goal, value + step) if goal > value else max(goal, value - step)
            if value <= 0.0:
                del self._hover_t[key]
            else:
                self._hover_t[key] = value
            changed.add(key)
        # A little extra around each button: its border is drawn on the edge.
        pad = max(1, int(round(self._dpi_scale)))
        return [
            (int(rx) - pad, int(ry) - pad, int(rw) + 2 * pad, int(rh) + 2 * pad)
            for rx, ry, rw, rh, it in self._rects
            if _item_key(it) in changed
        ]

    def _hover_level(self, idx: int, item: dict[str, Any]) -> float:
        if self._motion == "off":
            return 1.0 if idx == self._hover_idx else 0.0
        return self._hover_t.get(_item_key(item), 0.0)

    def _set_hover(self, idx: int) -> None:
        """Mouse moved onto / off a button: fade its colours (or switch them at once)."""
        import System.Windows.Forms as WF  # type: ignore

        if idx == self._hover_idx:
            return
        # A fade that starts now measures its first step from now, not from whenever
        # the last one ended.
        if not self._hover_moving():
            self._hover_last = time.monotonic()
        self._hover_idx = idx
        form = self._form
        if form is None or form.IsDisposed:
            return
        form.Cursor = WF.Cursors.Hand if idx >= 0 else WF.Cursors.Default
        if self._motion == "off":
            form.Invalidate()
            return
        self._sync_timer()

    def _action_items(self) -> list[dict[str, Any]]:
        return [a for a in self._last_actions[:9] if str(a.get("id", ""))]

    def _run_action(self, action_id: str) -> None:
        if not action_id:
            return
        self._last_action_id = action_id
        self._on_select_action(action_id, self._text)

    def _cancel_if_streaming(self) -> None:
        if self._streaming and self._on_cancel_busy:
            self._streaming = False
            self._on_cancel_busy()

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

        @_guarded
        def _on_mouse_move(_sender: Any, e: Any) -> None:
            self._set_hover(self._hit_test(int(e.X), int(e.Y)))

        @_guarded
        def _on_mouse_leave(_sender: Any, _e: Any) -> None:
            self._set_hover(-1)

        @_guarded
        def _on_mouse_down(_sender: Any, e: Any) -> None:
            if e.Button != WF.MouseButtons.Left:
                return
            idx = self._hit_test(int(e.X), int(e.Y))
            if idx >= 0:
                self._trigger_item(self._rects[idx][4])

        @_guarded
        def _on_key_down(_sender: Any, e: Any) -> None:
            code = int(e.KeyCode)
            if e.KeyCode == WF.Keys.Escape:
                if self._mode == "busy" and self._on_cancel_busy:
                    self._on_cancel_busy()
                self._hide_on_ui_thread(restore_prev=True)
                return
            if int(e.Modifiers) != 0:
                return  # leave Ctrl+C / Ctrl+A etc. to the result text box
            num = -1
            if 49 <= code <= 57:  # D1..D9
                num = code - 49
            elif 97 <= code <= 105:  # NumPad1..NumPad9
                num = code - 97
            if self._mode == "actions":
                if num >= 0:
                    action_items = [it for it in self._items if it["kind"] == "action"]
                    if num < len(action_items):
                        self._trigger_item(action_items[num])
                return
            if self._mode not in ("result", "error"):
                return
            # Result / error card: 1-9 runs another action on the same text,
            # R retries, O toggles the original text.
            if num >= 0:
                items = self._action_items()
                if num < len(items):
                    e.Handled = True
                    e.SuppressKeyPress = True
                    self._run_action(str(items[num].get("id", "")))
                return
            if e.KeyCode == WF.Keys.R:
                e.Handled = True
                e.SuppressKeyPress = True
                self._trigger_item({"kind": "retry"})
            elif e.KeyCode == WF.Keys.O and self._mode == "result":
                e.Handled = True
                e.SuppressKeyPress = True
                self._trigger_item({"kind": "orig"})

        @_guarded
        def _on_deactivate(_sender: Any, _e: Any) -> None:
            if not self._visible or self._mode in ("busy", "toast"):
                return
            shown_at = self._shown_at

            def _check_blur() -> None:
                remaining = 0.22 - (time.monotonic() - shown_at)
                if remaining > 0:
                    time.sleep(remaining)
                else:
                    time.sleep(0.05)
                if not self._visible or self._mode in ("busy", "toast") or self._shown_at != shown_at:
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

        orig = WF.TextBox()
        orig.Multiline = True
        orig.ReadOnly = True
        orig.WordWrap = True
        orig.BorderStyle = getattr(WF.BorderStyle, "None")
        orig.ScrollBars = getattr(WF.ScrollBars, "None")
        orig.TabStop = False
        orig.Visible = False
        form.Controls.Add(orig)
        self._orig_box = orig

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
        if kind == "retry":
            self._run_action(self._last_action_id)
            return
        if kind == "switch":
            self._cancel_if_streaming()
            self._show_on_ui_thread(
                self._text, self._last_actions, self._anchor, self._skin_id, self._ui_zoom
            )
            return
        if kind == "orig":
            if self._mode == "result":
                self._orig_expanded = not self._orig_expanded
                self._show_result_on_ui_thread(
                    self._status_text, self._result_text, self._streaming, self._result_elapsed
                )
            return
        if kind == "continue":
            self._cancel_if_streaming()
            result, title = self._result_text, self._status_text
            self._hide_on_ui_thread(restore_prev=False)
            if self._on_continue_result:
                self._on_continue_result(text, result, title)
            return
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
            self._last_action_id = str(item["id"])
            # Let app decide whether to morph tooltip into inline busy pill (replace mode)
            # or hide tooltip and open Quick Chat (chat mode).
            self._on_select_action(str(item["id"]), text)

    def _hide_on_ui_thread(self, restore_prev: bool = False) -> None:
        self._stop_timer()
        if not self._visible and self._form is not None and not self._form.Visible:
            return
        self._visible = False
        self._hover_idx = -1
        self._hover_t = {}
        if self._form is not None and not self._form.IsDisposed:
            try:
                self._form.Hide()
            except Exception:
                pass
        # Hiding is always instant (focus goes straight back to the target app); after
        # Hide, so a toast fading out is not flashed back to full opacity.
        self._reset_transients()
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

    def _paint_resources(self) -> tuple[Any, ...]:
        """(font_label, font_num, font_close, font_icon, colours) for _paint, cached."""
        import System.Drawing as Drawing  # type: ignore

        pal = self._palette
        key = (self._dpi_scale, id(pal))
        if self._paint_cache is not None and self._paint_cache_key == key:
            return self._paint_cache
        old = self._paint_cache
        font_label, font_num, font_close = self._make_fonts()
        font_icon = self._make_icon_font()

        def col(v: str) -> Any:
            return Drawing.ColorTranslator.FromHtml(v)

        colours = {
            "bg": col(pal["bg"]),
            "elev": col(pal["elevated"]),
            "hover": col(pal["hover"]),
            "border": col(pal["border"]),
            "text": col(pal["text"]),
            "muted": col(pal["muted"]),
            "accent": col(pal["accent"]),
            "accent_bg": col(pal["accent_bg"]),
            "danger": col(pal.get("danger", "#F87171")),
            "success": col(pal.get("success", SUCCESS_LIGHT if pal.get("light") else SUCCESS_DARK)),
        }
        self._paint_cache = (font_label, font_num, font_close, font_icon, colours)
        self._paint_cache_key = key
        if old is not None:
            for f in old[:4]:
                if f is not None:
                    try:
                        f.Dispose()
                    except Exception:
                        pass
        return self._paint_cache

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

    def _position_and_show(self, total_w: int, total_h: int, activate: bool = True) -> None:
        import System.Drawing as Drawing  # type: ignore

        was_shown = self._is_shown()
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
        pos = (int(pos_x), int(pos_y))
        if not was_shown:
            self._start_enter(pos, above=pos_y < atop)
        elif self._enter_t0:
            # Laid out again while still appearing (the busy pill right after a pick):
            # keep appearing from the same offset, toward the new place.
            dy = int(form.Location.Y) - self._enter_pos[1]
            self._enter_pos = pos
            form.Location = Drawing.Point(pos[0], pos[1] + dy)
        else:
            self._exit_t0 = 0.0  # a toast fading out, replaced in place
            if form.Opacity < 1.0:
                form.Opacity = 1.0
            form.Location = Drawing.Point(*pos)
        self._shown_at = time.monotonic()
        self._visible = True

        if not activate:
            # Toast: show without activation so the target app keeps keyboard focus.
            try:
                hwnd = int(form.Handle.ToInt64())
                _user32.ShowWindow(hwnd, SW_SHOWNOACTIVATE)
                _user32.SetWindowPos(
                    hwnd, HWND_TOPMOST, 0, 0, 0, 0,
                    SWP_NOACTIVATE | SWP_NOMOVE | SWP_NOSIZE | SWP_SHOWWINDOW,
                )
                apply_window_chrome(hwnd, dark=not bool(self._palette["light"]))
                form.Refresh()
            except Exception:
                log.exception("tooltip toast show failed")
            return

        form.Show()
        form.Refresh()

        try:
            hwnd = int(form.Handle.ToInt64())
            apply_window_chrome(hwnd, dark=not bool(self._palette["light"]))
            force_foreground("", always_on_top=True, hwnd=hwnd)
        except Exception:
            pass

    def _set_result_box_visible(self, visible: bool) -> None:
        for box in (self._result_box, self._orig_box):
            if box is not None and not box.IsDisposed:
                box.Visible = visible

    def _refresh_hover(self) -> None:
        """Re-derive the hovered button after a re-layout (streaming re-renders the
        card many times a second; resetting hover would make it flicker)."""
        import System.Windows.Forms as WF  # type: ignore

        try:
            pt = self._form.PointToClient(WF.Cursor.Position)
            idx = self._hit_test(int(pt.X), int(pt.Y))
        except Exception:
            idx = -1
        if idx != self._hover_idx and not self._hover_moving():
            self._hover_last = time.monotonic()
        self._hover_idx = idx
        try:
            self._form.Cursor = WF.Cursors.Hand if idx >= 0 else WF.Cursors.Default
        except Exception:
            pass

    def _show_status_on_ui_thread(self, mode: str, text: str) -> None:
        """Single-row pill: busy ("running X" + elapsed + Cancel), error (message +
        Retry + Close) or toast (confirmation, shown without focus)."""
        import System.Drawing as Drawing  # type: ignore

        self._refresh_motion()
        self._ensure_form()
        self._set_result_box_visible(False)
        self._mode = mode
        self._status_text = text
        self._streaming = False
        self._anim_step = 0
        self._chips_t0 = 0.0
        self._hover_t = {}  # new buttons
        if mode == "busy":
            self._busy_started = time.monotonic()
        scale = self._dpi_scale

        def sc(v: float) -> int:
            return max(1, int(round(v * scale)))

        pad_x = sc(10)
        pad_y = sc(6)
        btn_h = sc(28)
        dot_space = sc(18)
        gap = sc(10)
        btn_gap = sc(4)

        if mode == "busy":
            buttons = [("cancel", "取消 Esc")]
        elif mode == "error":
            buttons = ([("retry", "重試")] if self._last_action_id else []) + [("close", "關閉")]
        else:
            buttons = []

        font_label, font_num, font_close = self._make_fonts()
        bmp_tmp = Drawing.Bitmap(1, 1)
        g = Drawing.Graphics.FromImage(bmp_tmp)
        try:
            text_w = self._measure_text(g, text, font_label) + sc(6)
            if mode == "busy":
                # Room for the live elapsed counter (e.g. "12.3s").
                text_w += self._measure_text(g, "  88.8s", font_label)
            btn_ws = [self._measure_text(g, label, font_label) + sc(18) for _, label in buttons]
        finally:
            g.Dispose()
            bmp_tmp.Dispose()
            font_label.Dispose()
            font_num.Dispose()
            font_close.Dispose()

        status_w = dot_space + text_w
        self._rects = [(pad_x, pad_y, status_w, btn_h, {"kind": "status", "label": text, "clickable": False})]
        cur_x = pad_x + status_w + gap
        for (kind, label), bw in zip(buttons, btn_ws):
            self._rects.append(
                (cur_x, pad_y, bw, btn_h, {"kind": kind, "label": label, "clickable": True, "style": "pill"})
            )
            cur_x += bw + btn_gap
        self._hover_idx = -1
        total_w = (cur_x - btn_gap if buttons else pad_x + status_w) + pad_x
        total_h = btn_h + pad_y * 2

        self._position_and_show(total_w, total_h, activate=(mode != "toast"))
        self._sync_timer()

    def _result_suffix(self) -> str:
        if self._streaming:
            return "生成中" + "." * (int(time.monotonic() / 0.4) % 3 + 1)
        if self._result_elapsed is not None:
            return f"{self._result_elapsed:.1f}s"
        return ""

    def _show_result_on_ui_thread(
        self, title: str, result: str, streaming: bool = False, elapsed: float | None = None
    ) -> None:
        import System.Drawing as Drawing  # type: ignore
        import System.Windows.Forms as WF  # type: ignore

        self._refresh_motion()
        self._ensure_form()
        if self._mode != "result":
            self._hover_t = {}  # new buttons; a streamed re-layout keeps its hover fade
        self._chips_t0 = 0.0
        self._mode = "result"
        self._status_text = title
        self._result_text = result
        self._streaming = streaming
        self._result_elapsed = elapsed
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
        orig_pad = sc(6)
        min_w = sc(340)
        max_w = min(sc(480), (work_right - work_left) - sc(24))
        max_body_h = max(sc(80), min(sc(320), int((work_bottom - work_top) * 0.5)))
        max_orig_h = sc(110)

        orig_text = (self._text or "").strip()
        show_orig = self._orig_expanded and bool(orig_text)

        font_label, font_num, font_close = self._make_fonts()
        bmp_tmp = Drawing.Bitmap(1, 1)
        g = Drawing.Graphics.FromImage(bmp_tmp)
        try:
            title_w = self._measure_text(g, title, font_label) + sc(22)
            title_w += self._measure_text(g, "  生成中...", font_label)
            # Same anatomy as the Web UI .act-btn: 9px side padding, 12px icon, 5px gap.
            icon_w = sc(12) + sc(5)

            def ghost_w(label: str) -> int:
                return self._measure_text(g, label, font_label) + icon_w + sc(18)

            copy_w = ghost_w("已複製")
            paste_w = ghost_w("貼回")
            close_w = sc(26)
            retry_w = ghost_w("重試")
            switch_w = ghost_w("換動作")
            orig_w = ghost_w("原文")
            cont_w = ghost_w("在主視窗繼續")
            header_w = pad + title_w + gap + copy_w + btn_gap + paste_w + btn_gap + close_w + pad
            footer_w = pad + retry_w + btn_gap + switch_w + btn_gap + orig_w + gap * 2 + cont_w + pad
            one_line_w = self._measure_text(g, result.replace("\n", " "), font_label)
            total_w = max(min_w, min(max_w, max(header_w, footer_w, one_line_w + 2 * (pad + body_pad))))
            inner_w = total_w - 2 * (pad + body_pad)
            flags = (
                WF.TextFormatFlags.WordBreak
                | WF.TextFormatFlags.TextBoxControl
                | WF.TextFormatFlags.NoPrefix
            )
            text_sz = WF.TextRenderer.MeasureText(
                g, result or " ", font_label, Drawing.Size(int(inner_w), 100000), flags
            )
            text_h = int(text_sz.Height) + sc(4)
            orig_h = 0
            if show_orig:
                orig_sz = WF.TextRenderer.MeasureText(
                    g, orig_text, font_label, Drawing.Size(int(inner_w), 100000), flags
                )
                orig_h = int(orig_sz.Height) + sc(4)
        finally:
            g.Dispose()
            bmp_tmp.Dispose()
            font_num.Dispose()
            font_close.Dispose()

        overflow = text_h > max_body_h
        body_h = min(text_h, max_body_h)
        orig_overflow = orig_h > max_orig_h
        orig_box_h = min(orig_h, max_orig_h)

        header_y = pad
        cur_y = header_y + btn_h + gap
        orig_y = cur_y
        if show_orig:
            cur_y += orig_box_h + 2 * orig_pad + gap
        body_y = cur_y
        footer_y = body_y + body_h + 2 * body_pad + gap
        total_h = footer_y + btn_h + pad

        right = total_w - pad
        close_x = right - close_w
        paste_x = close_x - btn_gap - paste_w
        copy_x = paste_x - btn_gap - copy_w
        rects: list[tuple[int, int, int, int, dict[str, Any]]] = [
            (pad, header_y, max(sc(40), copy_x - gap - pad), btn_h, {"kind": "status", "label": title, "clickable": False}),
            (copy_x, header_y, copy_w, btn_h, {"kind": "copy", "label": "複製", "icon": "copy", "clickable": True}),
            (paste_x, header_y, paste_w, btn_h, {"kind": "paste", "label": "貼回", "icon": "paste", "clickable": True}),
            (close_x, header_y, close_w, btn_h, {"kind": "close", "label": "×", "clickable": True}),
        ]
        if show_orig:
            rects.append(
                (pad, orig_y, total_w - 2 * pad, orig_box_h + 2 * orig_pad, {"kind": "orig_body", "label": "", "clickable": False})
            )
        rects.append(
            (pad, body_y, total_w - 2 * pad, body_h + 2 * body_pad, {"kind": "body", "label": "", "clickable": False})
        )
        fx = pad
        for kind, label, icon, bw in (
            ("retry", "重試", "retry", retry_w),
            ("switch", "換動作", "switch", switch_w),
            ("orig", "原文", "collapse" if show_orig else "expand", orig_w),
        ):
            rects.append((fx, footer_y, bw, btn_h, {"kind": kind, "label": label, "icon": icon, "clickable": True}))
            fx += bw + btn_gap
        if self._on_continue_result is not None:
            rects.append(
                (right - cont_w, footer_y, cont_w, btn_h,
                 {"kind": "continue", "label": "在主視窗繼續", "icon": "continue", "clickable": True})
            )
        self._rects = rects

        pal = self._palette
        box = self._result_box
        if box is not None and not box.IsDisposed:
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
            box.Size = Drawing.Size(int(inner_w), int(body_h))
            if streaming and overflow:
                # Follow the answer as it grows.
                box.SelectionStart = len(box.Text)
                box.SelectionLength = 0
                box.ScrollToCaret()
            else:
                box.SelectionStart = 0
                box.SelectionLength = 0
            box.Visible = True
        else:
            font_label.Dispose()

        ob = self._orig_box
        if ob is not None and not ob.IsDisposed:
            if show_orig:
                ob.Font = self._result_font
                ob.BackColor = Drawing.ColorTranslator.FromHtml(pal["bg"])
                ob.ForeColor = Drawing.ColorTranslator.FromHtml(pal["muted"])
                ob.ScrollBars = WF.ScrollBars.Vertical if orig_overflow else getattr(WF.ScrollBars, "None")
                ob.Text = orig_text.replace("\r\n", "\n").replace("\n", "\r\n")
                ob.Location = Drawing.Point(int(pad + body_pad), int(orig_y + orig_pad))
                ob.Size = Drawing.Size(int(inner_w), int(orig_box_h))
                ob.SelectionStart = 0
                ob.SelectionLength = 0
                ob.Visible = True
            else:
                ob.Visible = False

        self._position_and_show(int(total_w), int(total_h))
        self._refresh_hover()
        self._sync_timer()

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
        self._reset_transients()
        self._refresh_motion()
        self._ensure_form()
        self._set_result_box_visible(False)
        self._mode = "actions"
        self._streaming = False
        self._text = text
        self._last_actions = [dict(a) for a in actions]
        self._skin_id = skin_id
        self._ui_zoom = ui_zoom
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
        self._hover_t = {}
        # Full motion: the chips appear one after another (also after 換動作).
        self._chips_t0 = time.monotonic() if self._motion == "full" else 0.0
        self._rebase_clocks = self._rebase_clocks or bool(self._chips_t0)
        self._position_and_show(total_w, total_h)
        self._sync_timer()

    def _refresh_motion(self) -> None:
        """Each fresh appearance reads the motion level again (the setting may have
        changed); a re-layout of a shown toolbar keeps the level it opened with."""
        if not self._is_shown():
            self._motion = self._current_motion()

    def _paint(self, g: Any) -> None:
        import System.Drawing as Drawing  # type: ignore
        import System.Drawing.Drawing2D as Drawing2D  # type: ignore
        import System.Windows.Forms as WF  # type: ignore

        g.SmoothingMode = Drawing2D.SmoothingMode.AntiAlias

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

        font_label, font_num, font_close, font_icon, cols = self._paint_resources()
        c_bg, c_elev, c_hover, c_border = cols["bg"], cols["elev"], cols["hover"], cols["border"]
        c_text, c_muted, c_accent, c_accent_bg = cols["text"], cols["muted"], cols["accent"], cols["accent_bg"]
        c_danger, c_success = cols["danger"], cols["success"]

        g.Clear(c_bg)

        fw = self._form.ClientSize.Width
        fh = self._form.ClientSize.Height
        pen_outer = Drawing.Pen(c_border, float(max(1.0, sc(1.0))))
        g.DrawRectangle(pen_outer, 0, 0, fw - 1, fh - 1)
        pen_outer.Dispose()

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

        anim_rects: list[tuple[int, int, int, int]] = []
        self._anim_collect = anim_rects
        # Full motion, just opened: chip i is `appear` of the way in, rising into place
        # with its colours coming out of the background (GDI text cannot be drawn
        # translucent, so the fade is a colour mix).
        chips_elapsed = (time.monotonic() - self._chips_t0) if self._chips_t0 else None
        for idx, (rx, ry, rw, rh, it) in enumerate(self._rects):
            hv = self._hover_level(idx, it)
            kind = it["kind"]
            appear = 1.0 if chips_elapsed is None else ease_out_cubic(chip_progress(idx, chips_elapsed))
            if appear <= 0.0:
                continue
            if appear < 1.0:
                ry = ry + int(round((1.0 - appear) * CHIP_RISE_DIP * scale))

            if kind == "status":
                self._paint_status(g, rx, ry, rw, rh, font_label, font_icon, flags_left, flags_center,
                                   c_bg, c_text, c_muted, c_accent, c_danger, c_success)
                continue

            if kind == "orig_body":
                # Original text: quiet panel with an accent rail on the left.
                rail = Drawing.SolidBrush(c_border)
                g.FillRectangle(rail, int(rx + sc(1)), int(ry + sc(2)), max(2, int(round(sc(2.5)))), int(rh - sc(4)))
                rail.Dispose()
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

            if kind in GHOST_KINDS and it.get("style") != "pill":
                # Ghost action button (Web UI .act-btn.ghost): no fill or border at
                # rest, accent tint on hover, success colour once copied.
                copied = bool(it.get("copied"))
                fill_col = _mix_color(c_bg, c_accent_bg, hv)
                fg_col = c_success if copied else _mix_color(c_muted, c_accent, hv)
                if hv > 0.0:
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
                    glyph = ICON_GLYPHS.get("check" if copied else str(it.get("icon", "copy")), "")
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

            pill = it.get("style") == "pill"
            if kind == "close" and not pill:
                rest_fill = c_bg
                fill_col = _mix_color(c_bg, c_hover, hv)
                txt_col = _mix_color(c_muted, c_text, hv)
            elif kind in ("custom", "cancel") or pill:
                rest_fill = c_elev if kind != "custom" else c_bg
                fill_col = _mix_color(rest_fill, c_accent_bg, hv)
                txt_col = _mix_color(c_muted, c_accent, hv)
            else:
                rest_fill = c_elev
                fill_col = _mix_color(c_elev, c_accent_bg, hv)
                txt_col = _mix_color(c_text, c_accent, hv)
            # Buttons with no border at rest grow one out of their own fill on hover.
            has_border = kind == "action" or pill or hv > 0.0
            border_col = _mix_color(c_border if (kind == "action" or pill) else rest_fill, c_accent, hv)
            badge_bg = _mix_color(c_bg, c_accent, hv)
            # The digit switches colour halfway through the badge fill: blended, both
            # would pass through the same mid colour and the digit would vanish.
            num_col = c_bg if hv >= 0.5 else c_accent
            if appear < 1.0:
                fill_col = _mix_color(c_bg, fill_col, appear)
                txt_col = _mix_color(fill_col, txt_col, appear)
                border_col = _mix_color(c_bg, border_col, appear)
                badge_bg = _mix_color(fill_col, badge_bg, appear)
                num_col = _mix_color(badge_bg, num_col, appear)

            path = make_round_path(float(rx), float(ry), float(rw), float(rh), sc(7.0))
            brush_fill = Drawing.SolidBrush(fill_col)
            g.FillPath(brush_fill, path)
            brush_fill.Dispose()

            if has_border:
                pen_btn = Drawing.Pen(border_col, float(max(1.0, sc(1.0))))
                g.DrawPath(pen_btn, path)
                pen_btn.Dispose()
            path.Dispose()

            if kind == "close" and not pill:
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
                bpath = make_round_path(float(bx), float(by), float(bw), float(bh), sc(4.5))
                br_b = Drawing.SolidBrush(badge_bg)
                g.FillPath(br_b, bpath)
                br_b.Dispose()
                bpath.Dispose()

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
        if self._needs_progress():
            self._paint_progress_bar(g, fw, fh, c_accent)
        self._anim_rects = anim_rects if self._needs_progress() else []

    def _paint_progress_bar(self, g: Any, fw: int, fh: int, c_accent: Any) -> None:
        """Indeterminate bar sliding along the bottom edge while a run is in flight."""
        import System.Drawing as Drawing  # type: ignore

        scale = self._dpi_scale
        bar_h = max(2, int(round(2 * scale)))
        seg_w = max(24, int(fw * 0.28))
        self._anim_collect.append((1, fh - 1 - bar_h, max(1, fw - 2), bar_h))
        phase = (time.monotonic() % BAR_PERIOD_S) / BAR_PERIOD_S
        # ease in-out so the segment glides instead of moving linearly
        eased = phase * phase * (3 - 2 * phase)
        x = int(-seg_w + eased * (fw + seg_w))
        x0, x1 = max(1, x), min(fw - 1, x + seg_w)
        if x1 <= x0:
            return
        br = Drawing.SolidBrush(c_accent)
        g.FillRectangle(br, x0, fh - 1 - bar_h, x1 - x0, bar_h)
        br.Dispose()

    def _paint_status(
        self, g: Any, rx: int, ry: int, rw: int, rh: int, font_label: Any, font_icon: Any,
        flags_left: Any, flags_center: Any, c_bg: Any, c_text: Any, c_muted: Any,
        c_accent: Any, c_danger: Any, c_success: Any,
    ) -> None:
        import math

        import System.Drawing as Drawing  # type: ignore
        import System.Windows.Forms as WF  # type: ignore

        scale = self._dpi_scale

        def sc(v: float) -> float:
            return v * scale

        mode = self._mode
        x = int(rx + sc(2))

        if mode == "toast" and font_icon is not None:
            col = c_success if self._toast_kind == "success" else c_danger
            icon_sz = int(round(sc(14)))
            WF.TextRenderer.DrawText(
                g, ICON_GLYPHS["check" if self._toast_kind == "success" else "warn"], font_icon,
                Drawing.Rectangle(x - int(sc(1)), int(ry), icon_sz, int(rh)), col, c_bg, flags_center,
            )
        else:
            dot_d = max(6, int(round(sc(7))))
            dot_y = int(ry + (rh - dot_d) / 2)
            if mode == "error":
                dot_col = c_danger
            elif mode == "toast":
                dot_col = c_success
            else:
                dot_col = c_accent
            if self._needs_progress():
                # Breathing dot: fades between 35% and 100% opacity.
                t = time.monotonic()
                alpha = int(90 + 165 * (0.5 + 0.5 * math.sin(t * 2 * math.pi / 1.1)))
                dot_col = Drawing.Color.FromArgb(alpha, dot_col)
            br_dot = Drawing.SolidBrush(dot_col)
            g.FillEllipse(br_dot, x, dot_y, dot_d, dot_d)
            br_dot.Dispose()
            if self._needs_progress():
                self._anim_collect.append((x - 1, dot_y - 1, dot_d + 2, dot_d + 2))

        tx = int(rx + sc(16))
        main = self._status_text
        main_col = c_danger if mode == "error" else c_text
        main_w = self._measure_text(g, main, font_label)
        avail = int(rw - sc(14))
        WF.TextRenderer.DrawText(
            g, main, font_label, Drawing.Rectangle(tx, int(ry), max(1, min(avail, main_w + int(sc(2)))), int(rh)),
            main_col, c_bg, flags_left,
        )
        suffix = ""
        if mode == "busy":
            suffix = f"{max(0.0, time.monotonic() - self._busy_started):.1f}s"
        elif mode == "result":
            suffix = self._result_suffix()
        if suffix:
            sx = tx + main_w + int(sc(8))
            sw = int(rx + rw) - sx
            if self._needs_progress() and sw > 0:
                self._anim_collect.append((sx, int(ry), sw, int(rh)))
            if sw > 4:
                WF.TextRenderer.DrawText(
                    g, suffix, font_label, Drawing.Rectangle(sx, int(ry), sw, int(rh)),
                    c_muted, c_bg, flags_left | WF.TextFormatFlags.EndEllipsis,
                )
