from __future__ import annotations

from hotkey import glass_supported, set_glass_backdrop


def test_glass_needs_windows_11_22h2() -> None:
    assert glass_supported(19045) is False  # Windows 10 22H2
    assert glass_supported(22000) is False  # Windows 11 21H2: no DWMWA_SYSTEMBACKDROP_TYPE
    assert glass_supported(22621) is True
    assert glass_supported(26100) is True


def test_glass_without_a_window_reports_off() -> None:
    assert set_glass_backdrop(0, True) is False
    assert set_glass_backdrop(0, False) is False
