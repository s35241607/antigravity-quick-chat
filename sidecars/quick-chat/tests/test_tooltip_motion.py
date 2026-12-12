from __future__ import annotations

import pytest

import selection_tooltip as st


def test_resolve_motion_matches_the_page():
    # Same table as utils/__tests__/motion.test.ts (resolveMotion).
    assert st.resolve_motion("full", "midnight", False) == "full"
    assert st.resolve_motion("reduced", "midnight", False) == "reduced"
    assert st.resolve_motion("off", "midnight", False) == "off"
    assert st.resolve_motion("full", "midnight", True) == "reduced"
    assert st.resolve_motion("full", "contrast", False) == "reduced"
    assert st.resolve_motion("off", "contrast", True) == "off"
    assert st.resolve_motion(None, "midnight", False) == "full"
    assert st.resolve_motion("wild", "midnight", False) == "full"


def test_system_reduced_motion_is_a_bool():
    assert isinstance(st.system_reduced_motion(), bool)


def test_ease_out_cubic_ends_and_clamps():
    assert st.ease_out_cubic(0.0) == 0.0
    assert st.ease_out_cubic(1.0) == 1.0
    assert st.ease_out_cubic(-1.0) == 0.0
    assert st.ease_out_cubic(2.0) == 1.0
    # Ease-out: most of the way there early on.
    assert st.ease_out_cubic(0.5) == pytest.approx(0.875)


def test_mix_rgb_ends_middle_and_clamp():
    a, b = (0, 100, 255), (255, 0, 55)
    assert st.mix_rgb(a, b, 0.0) == a
    assert st.mix_rgb(a, b, 1.0) == b
    assert st.mix_rgb(a, b, 0.5) == (128, 50, 155)
    assert st.mix_rgb(a, b, -3.0) == a
    assert st.mix_rgb(a, b, 7.0) == b


def test_chips_appear_one_after_another():
    assert st.chip_progress(0, 0.0) == 0.0
    # The first chip starts after the lead-in and is done one chip duration later.
    assert st.chip_progress(0, st.CHIP_LEAD_S) == 0.0
    assert st.chip_progress(0, st.CHIP_LEAD_S + st.CHIP_S) == 1.0
    # Each later chip starts one stagger step after the one before it.
    mid = st.CHIP_LEAD_S + st.CHIP_S / 2
    assert st.chip_progress(0, mid) > st.chip_progress(1, mid) > st.chip_progress(2, mid)
    # Chips after the ninth share the ninth's delay.
    assert st.chip_progress(10, 0.25) == st.chip_progress(8, 0.25)


def test_chips_duration_covers_the_last_chip():
    for count in (1, 3, 9, 11):
        end = st.chips_duration(count)
        assert st.chip_progress(count - 1, end) == 1.0
        assert st.chip_progress(count - 1, end - 0.01) < 1.0
    # The whole row is in within half a second, however many actions there are.
    assert st.chips_duration(11) < 0.5
