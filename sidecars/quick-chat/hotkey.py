from __future__ import annotations

import ctypes
import ctypes.wintypes as wintypes
import os
import subprocess
import threading
import time
from pathlib import Path
from typing import Callable

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32
shell32 = getattr(ctypes.windll, "shell32", None)
dwmapi = getattr(ctypes.windll, "dwmapi", None)

DWMWA_USE_IMMERSIVE_DARK_MODE = 20
DWMWA_WINDOW_CORNER_PREFERENCE = 33
DWMWA_BORDER_COLOR = 34
DWMWCP_ROUND = 2

WM_HOTKEY = 0x0312
WM_QUIT = 0x0012
WM_APP_REBIND = 0x8001
WM_SETICON = 0x0080

ICON_SMALL = 0
ICON_BIG = 1
IMAGE_ICON = 1
LR_LOADFROMFILE = 0x00000010
LR_DEFAULTSIZE = 0x00000040

MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_WIN = 0x0008
MOD_NOREPEAT = 0x4000

SW_RESTORE = 9
SW_SHOW = 5
HWND_TOPMOST = -1
HWND_NOTOPMOST = -2
SWP_NOMOVE = 0x0002
SWP_NOSIZE = 0x0001
SWP_NOZORDER = 0x0004
SWP_NOACTIVATE = 0x0010
SWP_SHOWWINDOW = 0x0040
MONITOR_DEFAULTTONEAREST = 2

CF_UNICODETEXT = 13
GMEM_MOVEABLE = 0x0002

VK_CONTROL = 0x11
VK_MENU = 0x12
VK_SHIFT = 0x10
VK_LCONTROL = 0xA2
VK_LMENU = 0xA4
VK_LSHIFT = 0xA0
VK_RMENU = 0xA5
VK_RSHIFT = 0xA1
VK_RCONTROL = 0xA3
KEYEVENTF_KEYUP = 0x0002

ERROR_ALREADY_EXISTS = 183

# Configure Win32 clipboard function signatures safely for 64-bit Windows
kernel32.GlobalLock.argtypes = [wintypes.HGLOBAL]
kernel32.GlobalLock.restype = ctypes.c_void_p
kernel32.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
kernel32.GlobalUnlock.restype = wintypes.BOOL
kernel32.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
kernel32.GlobalAlloc.restype = wintypes.HGLOBAL
user32.GetClipboardData.argtypes = [wintypes.UINT]
user32.GetClipboardData.restype = wintypes.HANDLE
user32.SetClipboardData.argtypes = [wintypes.UINT, wintypes.HANDLE]
user32.SetClipboardData.restype = wintypes.HANDLE
user32.GetForegroundWindow.argtypes = []
user32.GetForegroundWindow.restype = wintypes.HWND
user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
user32.GetWindowThreadProcessId.restype = wintypes.DWORD
user32.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
user32.GetAncestor.restype = wintypes.HWND
GA_ROOT = 2
GA_ROOTOWNER = 3


class LASTINPUTINFO(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.UINT), ("dwTime", wintypes.DWORD)]


class MONITORINFO(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("rcMonitor", wintypes.RECT),
        ("rcWork", wintypes.RECT),
        ("dwFlags", wintypes.DWORD),
    ]


user32.GetLastInputInfo.argtypes = [ctypes.POINTER(LASTINPUTINFO)]
user32.GetLastInputInfo.restype = wintypes.BOOL
user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
user32.GetWindowRect.restype = wintypes.BOOL
user32.MonitorFromWindow.argtypes = [wintypes.HWND, wintypes.DWORD]
user32.MonitorFromWindow.restype = wintypes.HMONITOR
user32.GetMonitorInfoW.argtypes = [wintypes.HMONITOR, ctypes.POINTER(MONITORINFO)]
user32.GetMonitorInfoW.restype = wintypes.BOOL
if hasattr(user32, "GetDpiForWindow"):
    user32.GetDpiForWindow.argtypes = [wintypes.HWND]
    user32.GetDpiForWindow.restype = wintypes.UINT
kernel32.GetTickCount.restype = wintypes.DWORD

VK_MAP: dict[str, int] = {
    "SPACE": 0x20,
    "TAB": 0x09,
    "ENTER": 0x0D,
    "ESC": 0x1B,
    "ESCAPE": 0x1B,
    "BACKSPACE": 0x08,
    "INSERT": 0x2D,
    "DELETE": 0x2E,
    "HOME": 0x24,
    "END": 0x23,
    "PAGEUP": 0x21,
    "PAGEDOWN": 0x22,
    "UP": 0x26,
    "DOWN": 0x28,
    "LEFT": 0x25,
    "RIGHT": 0x27,
    "`": 0xC0,
    "BACKQUOTE": 0xC0,
    "-": 0xBD,
    "=": 0xBB,
    "[": 0xDB,
    "]": 0xDD,
    "\\": 0xDC,
    ";": 0xBA,
    "'": 0xDE,
    ",": 0xBC,
    ".": 0xBE,
    "/": 0xBF,
    "F1": 0x70,
    "F2": 0x71,
    "F3": 0x72,
    "F4": 0x73,
    "F5": 0x74,
    "F6": 0x75,
    "F7": 0x76,
    "F8": 0x77,
    "F9": 0x78,
    "F10": 0x79,
    "F11": 0x7A,
    "F12": 0x7B,
}
for _ch in "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789":
    VK_MAP[_ch] = ord(_ch)


def parse_hotkey(hotkey_str: str) -> tuple[int, int]:
    parts = [p.strip().upper() for p in hotkey_str.split("+") if p.strip()]
    mods = MOD_NOREPEAT
    vk = 0
    for part in parts:
        if part in ("ALT", "OPTION"):
            mods |= MOD_ALT
        elif part in ("CTRL", "CONTROL"):
            mods |= MOD_CONTROL
        elif part == "SHIFT":
            mods |= MOD_SHIFT
        elif part in ("WIN", "META", "SUPER"):
            mods |= MOD_WIN
        elif part in VK_MAP:
            vk = VK_MAP[part]
        else:
            raise ValueError(f"不支援的按鍵: {part}")
    if vk == 0:
        raise ValueError(f"熱鍵缺少主按鍵: {hotkey_str}")
    return mods, vk


class SingleInstanceLock:
    def __init__(self, name: str = "Local\\AntigravityQuickChatSingleton") -> None:
        self._name = name
        self._handle: int | None = None

    def acquire(self) -> bool:
        handle = kernel32.CreateMutexW(None, False, self._name)
        if not handle:
            return True
        if kernel32.GetLastError() == ERROR_ALREADY_EXISTS:
            kernel32.CloseHandle(handle)
            return False
        self._handle = handle
        return True

    def release(self) -> None:
        if self._handle:
            kernel32.CloseHandle(self._handle)
            self._handle = None


class MultiHotkeyManager:
    """Manages multiple Windows global hotkeys on a single Win32 message thread."""

    def __init__(
        self,
        bindings: dict[str, str],
        callbacks: dict[str, Callable[[], None]],
    ) -> None:
        self._bindings = dict(bindings)
        self._callbacks = dict(callbacks)
        self._id_to_name: dict[int, str] = {}
        self._thread: threading.Thread | None = None
        self._thread_id: int = 0
        self._ready = threading.Event()
        self._rebind_done = threading.Event()
        self._lock = threading.Lock()
        self.statuses: dict[str, tuple[bool, str | None]] = {}

    def start(self) -> None:
        self._thread = threading.Thread(target=self._loop, daemon=True, name="QuickChatHotkeys")
        self._thread.start()
        self._ready.wait(timeout=3.0)

    def _register_all(self) -> None:
        for hk_id in list(self._id_to_name.keys()):
            user32.UnregisterHotKey(None, hk_id)
        self._id_to_name.clear()
        self.statuses.clear()

        next_id = 1
        for name, hk_str in self._bindings.items():
            hk_clean = (hk_str or "").strip()
            if not hk_clean:
                self.statuses[name] = (False, None)
                continue
            try:
                mods, vk = parse_hotkey(hk_clean)
            except ValueError as exc:
                self.statuses[name] = (False, str(exc))
                continue
            ok = bool(user32.RegisterHotKey(None, next_id, mods, vk))
            if ok:
                self._id_to_name[next_id] = name
                self.statuses[name] = (True, None)
                next_id += 1
            else:
                err_code = kernel32.GetLastError()
                self.statuses[name] = (
                    False,
                    f"無法註冊 {hk_clean}（錯誤碼 {err_code}，可能被其他應用程式佔用）",
                )

    def _loop(self) -> None:
        self._thread_id = kernel32.GetCurrentThreadId()
        msg = wintypes.MSG()
        user32.PeekMessageW(ctypes.byref(msg), None, 0, 0, 0)
        self._register_all()
        self._ready.set()

        while True:
            res = user32.GetMessageW(ctypes.byref(msg), None, 0, 0)
            if res <= 0:
                break
            if msg.message == WM_HOTKEY:
                name = self._id_to_name.get(int(msg.wParam))
                cb = self._callbacks.get(name or "")
                if cb:
                    # Run callback on worker thread so message loop stays instant
                    threading.Thread(target=cb, daemon=True, name=f"HotkeyCb-{name}").start()
            elif msg.message == WM_APP_REBIND:
                self._register_all()
                self._rebind_done.set()

        for hk_id in list(self._id_to_name.keys()):
            user32.UnregisterHotKey(None, hk_id)

    def update_hotkeys(self, bindings: dict[str, str]) -> dict[str, tuple[bool, str | None]]:
        with self._lock:
            self._bindings = dict(bindings)
            if not self._thread_id:
                return self.statuses
            self._rebind_done.clear()
            user32.PostThreadMessageW(self._thread_id, WM_APP_REBIND, 0, 0)
            self._rebind_done.wait(timeout=2.0)
            return dict(self.statuses)

    def get_status(self, name: str) -> tuple[bool, str | None]:
        return self.statuses.get(name, (False, None))

    def stop(self) -> None:
        if self._thread_id:
            user32.PostThreadMessageW(self._thread_id, WM_QUIT, 0, 0)


# Backwards-compatible single-hotkey helper (used by quick diagnostic scripts)
class GlobalHotkeyManager(MultiHotkeyManager):
    def __init__(self, hotkey: str, on_trigger: Callable[[], None]) -> None:
        super().__init__({"main": hotkey}, {"main": on_trigger})

    @property
    def active(self) -> bool:
        return self.get_status("main")[0]

    @property
    def error(self) -> str | None:
        return self.get_status("main")[1]


def get_clipboard_text() -> str | None:
    if not user32.OpenClipboard(None):
        return None
    try:
        handle = user32.GetClipboardData(CF_UNICODETEXT)
        if not handle:
            return None
        ptr = kernel32.GlobalLock(handle)
        if not ptr:
            return None
        try:
            return ctypes.wstring_at(ptr)
        finally:
            kernel32.GlobalUnlock(handle)
    except Exception:
        return None
    finally:
        user32.CloseClipboard()


def set_clipboard_text(text: str) -> bool:
    if not user32.OpenClipboard(None):
        return False
    try:
        user32.EmptyClipboard()
        encoded = (text + "\0").encode("utf-16le")
        hmem = kernel32.GlobalAlloc(GMEM_MOVEABLE, len(encoded))
        if not hmem:
            return False
        ptr = kernel32.GlobalLock(hmem)
        if not ptr:
            return False
        ctypes.memmove(ptr, encoded, len(encoded))
        kernel32.GlobalUnlock(hmem)
        user32.SetClipboardData(CF_UNICODETEXT, hmem)
        return True
    except Exception:
        return False
    finally:
        user32.CloseClipboard()


def capture_selected_text(restore_previous: bool = True) -> str:
    """Release modifier keys, send Ctrl+C to active window, and capture selected text."""
    prev_text = get_clipboard_text()
    seq_before = int(user32.GetClipboardSequenceNumber())

    # Small pause & ensure Alt/Shift are released so active app sees a clean Ctrl+C
    time.sleep(0.05)
    for vk in (VK_LMENU, VK_RMENU, VK_MENU, VK_LSHIFT, VK_RSHIFT, VK_SHIFT):
        user32.keybd_event(vk, 0, KEYEVENTF_KEYUP, 0)
    time.sleep(0.03)

    user32.keybd_event(VK_CONTROL, 0, 0, 0)
    user32.keybd_event(ord("C"), 0, 0, 0)
    time.sleep(0.02)
    user32.keybd_event(ord("C"), 0, KEYEVENTF_KEYUP, 0)
    user32.keybd_event(VK_CONTROL, 0, KEYEVENTF_KEYUP, 0)

    captured = ""
    deadline = time.monotonic() + 0.35
    while time.monotonic() < deadline:
        time.sleep(0.03)
        if int(user32.GetClipboardSequenceNumber()) != seq_before:
            text = get_clipboard_text()
            if text and text.strip():
                captured = text.strip()
            break

    if restore_previous and prev_text is not None and captured:
        def _restore() -> None:
            time.sleep(0.12)
            set_clipboard_text(prev_text)

        threading.Thread(target=_restore, daemon=True).start()

    return captured


def find_window_by_title(title: str) -> int:
    return int(user32.FindWindowW(None, title) or 0)


def get_foreground_info() -> tuple[int, int]:
    """Return (foreground root hwnd, owning pid); (0, 0) when there is none."""
    fg = user32.GetForegroundWindow()
    if not fg:
        return 0, 0
    root = user32.GetAncestor(fg, GA_ROOT) or fg
    pid = wintypes.DWORD(0)
    user32.GetWindowThreadProcessId(root, ctypes.byref(pid))
    return int(root), int(pid.value)


def get_idle_ms() -> int:
    """Milliseconds since the last keyboard/mouse input anywhere on the desktop."""
    info = LASTINPUTINFO()
    info.cbSize = ctypes.sizeof(LASTINPUTINFO)
    if not user32.GetLastInputInfo(ctypes.byref(info)):
        return 0
    return (int(kernel32.GetTickCount()) - int(info.dwTime)) & 0xFFFFFFFF


def describe_window(hwnd: int, pid: int) -> str:
    """'exe | class | title' for logging which window took the foreground."""
    exe = "?"
    try:
        h = kernel32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        if h:
            buf = ctypes.create_unicode_buffer(520)
            n = wintypes.DWORD(520)
            if kernel32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(n)):
                exe = buf.value
            kernel32.CloseHandle(h)
        cls = ctypes.create_unicode_buffer(256)
        user32.GetClassNameW(wintypes.HWND(hwnd), cls, 256)
        title = ctypes.create_unicode_buffer(256)
        user32.GetWindowTextW(wintypes.HWND(hwnd), title, 256)
        return f"{exe} | {cls.value} | {title.value[:60]}"
    except Exception:
        return exe


def get_root_owner(hwnd: int) -> int:
    """Top-level owner of a window (e.g. the form that owns a modal file dialog)."""
    if not hwnd:
        return 0
    return int(user32.GetAncestor(hwnd, GA_ROOTOWNER) or 0)


def force_foreground(title: str, always_on_top: bool = True, hwnd: int = 0) -> None:
    if not hwnd:
        hwnd = find_window_by_title(title)
    if not hwnd:
        return
    try:
        if get_foreground_info()[0] == hwnd:
            # Already active (WinForms Show+Activate succeeded): skip the
            # z-order / AttachThreadInput dance, which can bounce activation.
            set_window_topmost(hwnd, always_on_top)
            return
        user32.ShowWindow(hwnd, SW_SHOW)
        user32.ShowWindow(hwnd, SW_RESTORE)
        fg_hwnd = user32.GetForegroundWindow()
        fg_tid = user32.GetWindowThreadProcessId(fg_hwnd, None) if fg_hwnd else 0
        cur_tid = kernel32.GetCurrentThreadId()
        win_tid = user32.GetWindowThreadProcessId(hwnd, None)

        attached_fg = False
        attached_win = False
        if fg_tid and fg_tid != cur_tid:
            attached_fg = bool(user32.AttachThreadInput(cur_tid, fg_tid, True))
        if win_tid and win_tid != cur_tid:
            attached_win = bool(user32.AttachThreadInput(cur_tid, win_tid, True))

        flags = SWP_NOMOVE | SWP_NOSIZE | SWP_SHOWWINDOW
        user32.SetWindowPos(hwnd, HWND_TOPMOST, 0, 0, 0, 0, flags)
        if not always_on_top:
            user32.SetWindowPos(hwnd, HWND_NOTOPMOST, 0, 0, 0, 0, flags)
        user32.BringWindowToTop(hwnd)
        user32.SetForegroundWindow(hwnd)
        user32.SetFocus(hwnd)

        if attached_win:
            user32.AttachThreadInput(cur_tid, win_tid, False)
        if attached_fg:
            user32.AttachThreadInput(cur_tid, fg_tid, False)
    except Exception:
        pass


SHOW_EVENT_NAME = "Local\\AntigravityQuickChatShowEvent"


def signal_existing_instance() -> bool:
    EVENT_MODIFY_STATE = 0x0002
    handle = kernel32.OpenEventW(EVENT_MODIFY_STATE, False, SHOW_EVENT_NAME)
    if not handle:
        return False
    try:
        return bool(kernel32.SetEvent(handle))
    finally:
        kernel32.CloseHandle(handle)


class ShowSignalListener:
    def __init__(self, on_show: Callable[[], None]) -> None:
        self._on_show = on_show
        self._handle: int | None = None
        self._stop = False

    def start(self) -> None:
        self._handle = kernel32.CreateEventW(None, False, False, SHOW_EVENT_NAME)
        if not self._handle:
            return
        threading.Thread(target=self._loop, daemon=True, name="QuickChatShowSignal").start()

    def _loop(self) -> None:
        WAIT_OBJECT_0 = 0x00000000
        while not self._stop and self._handle:
            res = kernel32.WaitForSingleObject(self._handle, 500)
            if res == WAIT_OBJECT_0 and not self._stop:
                try:
                    self._on_show()
                except Exception:
                    pass

    def stop(self) -> None:
        self._stop = True
        if self._handle:
            kernel32.SetEvent(self._handle)
            kernel32.CloseHandle(self._handle)
            self._handle = None


def get_screen_center(width: int, height: int) -> tuple[int, int]:
    sw = int(user32.GetSystemMetrics(0))
    sh = int(user32.GetSystemMetrics(1))
    x = max(20, (sw - width) // 2)
    y = max(20, int((sh - height) * 0.36))
    return x, y


def get_window_dpi(hwnd: int) -> int:
    if hwnd and hasattr(user32, "GetDpiForWindow"):
        try:
            dpi = int(user32.GetDpiForWindow(wintypes.HWND(hwnd)))
            if dpi > 0:
                return dpi
        except Exception:
            pass
    return 96


def resize_window_centered(
    hwnd: int,
    logical_width: int,
    logical_height: int,
    min_logical_width: int = 500,
    min_logical_height: int = 420,
) -> bool:
    """Resize a Win32 window around its current center using per-monitor DPI,
    clamped within the current monitor's work area."""
    if not hwnd:
        return False
    try:
        rect = wintypes.RECT()
        if not user32.GetWindowRect(wintypes.HWND(hwnd), ctypes.byref(rect)):
            return False

        dpi = get_window_dpi(hwnd)
        dpi_scale = dpi / 96.0
        min_w = max(100, int(round(min_logical_width * dpi_scale)))
        min_h = max(100, int(round(min_logical_height * dpi_scale)))
        target_w = max(min_w, int(round(logical_width * dpi_scale)))
        target_h = max(min_h, int(round(logical_height * dpi_scale)))

        cx = (rect.left + rect.right) // 2
        cy = (rect.top + rect.bottom) // 2

        hmon = user32.MonitorFromWindow(wintypes.HWND(hwnd), MONITOR_DEFAULTTONEAREST)
        work_left = 0
        work_top = 0
        work_right = int(user32.GetSystemMetrics(0))
        work_bottom = int(user32.GetSystemMetrics(1))
        if hmon:
            mi = MONITORINFO()
            mi.cbSize = ctypes.sizeof(MONITORINFO)
            if user32.GetMonitorInfoW(hmon, ctypes.byref(mi)):
                work_left = int(mi.rcWork.left)
                work_top = int(mi.rcWork.top)
                work_right = int(mi.rcWork.right)
                work_bottom = int(mi.rcWork.bottom)

        work_w = max(min_w, work_right - work_left)
        work_h = max(min_h, work_bottom - work_top)
        target_w = min(target_w, work_w)
        target_h = min(target_h, work_h)

        new_x = cx - target_w // 2
        new_y = cy - target_h // 2
        new_x = max(work_left, min(new_x, work_right - target_w))
        new_y = max(work_top, min(new_y, work_bottom - target_h))

        return bool(
            user32.SetWindowPos(
                wintypes.HWND(hwnd),
                0,
                int(new_x),
                int(new_y),
                int(target_w),
                int(target_h),
                SWP_NOZORDER | SWP_NOACTIVATE,
            )
        )
    except Exception:
        return False


def set_app_user_model_id(app_id: str = "Antigravity.QuickChat") -> None:
    if shell32 is None:
        return
    try:
        shell32.SetCurrentProcessExplicitAppUserModelID(app_id)
    except Exception:
        pass


def set_window_icon(hwnd: int, ico_path: str) -> None:
    if not hwnd or not ico_path:
        return
    try:
        user32.LoadImageW.restype = wintypes.HANDLE
        h_small = user32.LoadImageW(None, ico_path, IMAGE_ICON, 16, 16, LR_LOADFROMFILE)
        h_big = user32.LoadImageW(None, ico_path, IMAGE_ICON, 48, 48, LR_LOADFROMFILE)
        if not h_big:
            h_big = user32.LoadImageW(None, ico_path, IMAGE_ICON, 0, 0, LR_LOADFROMFILE | LR_DEFAULTSIZE)
        if h_small:
            user32.SendMessageW(hwnd, WM_SETICON, ICON_SMALL, h_small)
        if h_big:
            user32.SendMessageW(hwnd, WM_SETICON, ICON_BIG, h_big)
    except Exception:
        pass


def set_window_topmost(hwnd: int, always_on_top: bool) -> None:
    """Thread-safe Win32 TopMost toggle (avoids pywebview WinForms cross-thread TopMost deadlock)."""
    if not hwnd:
        return
    try:
        z_order = HWND_TOPMOST if always_on_top else HWND_NOTOPMOST
        user32.SetWindowPos(
            hwnd, z_order, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE
        )
    except Exception:
        pass


def apply_window_chrome(hwnd: int, dark: bool = True) -> None:
    if not hwnd or dwmapi is None:
        return
    try:
        corner = ctypes.c_int(DWMWCP_ROUND)
        dwmapi.DwmSetWindowAttribute(
            hwnd, DWMWA_WINDOW_CORNER_PREFERENCE, ctypes.byref(corner), ctypes.sizeof(corner)
        )
        dark_val = ctypes.c_int(1 if dark else 0)
        dwmapi.DwmSetWindowAttribute(
            hwnd, DWMWA_USE_IMMERSIVE_DARK_MODE, ctypes.byref(dark_val), ctypes.sizeof(dark_val)
        )
        border_color = ctypes.c_uint(0x002C2A2A if dark else 0x00DEDCE0)
        dwmapi.DwmSetWindowAttribute(
            hwnd, DWMWA_BORDER_COLOR, ctypes.byref(border_color), ctypes.sizeof(border_color)
        )
    except Exception:
        pass


def copy_to_clipboard(text: str) -> None:
    if set_clipboard_text(text):
        return
    try:
        subprocess.run(
            ["clip"],
            input=text.encode("utf-16le"),
            creationflags=subprocess.CREATE_NO_WINDOW,
            check=False,
        )
    except Exception:
        pass


def _startup_vbs_path() -> Path:
    appdata = os.environ.get("APPDATA") or str(Path.home() / "AppData" / "Roaming")
    return Path(appdata) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup" / "AntigravityQuickChat.vbs"


def get_startup_enabled() -> bool:
    return _startup_vbs_path().exists()


def set_startup_enabled(enabled: bool, pythonw_path: Path, app_path: Path) -> bool:
    vbs = _startup_vbs_path()
    try:
        if enabled:
            vbs.parent.mkdir(parents=True, exist_ok=True)
            py_esc = str(pythonw_path).replace('"', '""')
            app_esc = str(app_path).replace('"', '""')
            cwd_esc = str(app_path.parent).replace('"', '""')
            script = (
                'Set WshShell = CreateObject("WScript.Shell")\n'
                f'WshShell.CurrentDirectory = "{cwd_esc}"\n'
                f'WshShell.Run """{py_esc}"" ""{app_esc}""", 0, False\n'
            )
            vbs.write_text(script, encoding="utf-8")
            return True
        else:
            if vbs.exists():
                vbs.unlink()
            return False
    except Exception:
        return get_startup_enabled()
