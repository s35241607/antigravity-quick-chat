from __future__ import annotations

import pytest

import engines


@pytest.mark.parametrize(
    ("slug", "expected"),
    [
        ("cc:sonnet", (engines.ENGINE_CLAUDE_CODE, "sonnet")),
        ("capi:claude-opus-5-5", (engines.ENGINE_CLAUDE_API, "claude-opus-5-5")),
        ("codex:gpt-5", (engines.ENGINE_CODEX, "gpt-5")),
        ("gapi:gemini-2.5-flash", (engines.ENGINE_GEMINI_API, "gemini-2.5-flash")),
        ("Gemini 4 Hydrogen (Low)", (engines.ENGINE_AGY, "Gemini 4 Hydrogen (Low)")),
        ("", (engines.ENGINE_AGY, "")),
    ],
)
def test_split_engine(slug: str, expected: tuple[str, str]) -> None:
    assert engines.split_engine(slug) == expected


def test_split_effort() -> None:
    assert engines.split_effort("claude-opus-5-5@high") == ("claude-opus-5-5", "high")
    assert engines.split_effort("claude-sonnet-5-5")[1] == engines.QUICK_EFFORT
    # Legacy short aliases map to full model ids; the effort suffix is kept.
    base, effort = engines.split_effort("opus@max")
    assert base.startswith("claude-") and effort == "max"


@pytest.mark.parametrize("bad", ["sonnet&calc", "a|b", "x>y", "a b", "a\"b", ""])
def test_claude_code_command_rejects_shell_characters(bad: str) -> None:
    with pytest.raises(ValueError):
        engines.claude_code_command("claude.cmd", bad)


def test_claude_code_command_is_read_only() -> None:
    cmd = engines.claude_code_command("claude.cmd", "claude-sonnet-5-5[1m]", "low")
    assert cmd[cmd.index("--tools") + 1] == "Read"
    assert "--no-session-persistence" in cmd


def test_no_window_kwargs_hide_the_console() -> None:
    kw = engines._no_window_kwargs()
    assert kw["creationflags"] and kw["startupinfo"].wShowWindow == 0


def test_claude_models_cache_skips_the_cli_for_a_day(tmp_path, monkeypatch) -> None:
    import engines

    exe = tmp_path / "claude.exe"
    exe.write_text("x")
    models = [{"slug": "cc:claude-test", "label": "Claude · Test", "engine": "claude-code"}]
    monkeypatch.setattr(engines, "_claude_code_models_cache", None)
    engines._save_claude_models_cache(str(exe), models)
    assert engines._load_claude_models_cache(str(exe)) == models
    # The CLI is never started on a cache hit.
    monkeypatch.setattr(engines.subprocess, "Popen", lambda *a, **k: (_ for _ in ()).throw(AssertionError("spawned")))
    assert engines._claude_code_models(str(exe)) == models


def test_claude_models_cache_expires_and_follows_updates(tmp_path, monkeypatch) -> None:
    import os
    import engines

    exe = tmp_path / "claude.exe"
    exe.write_text("x")
    models = [{"slug": "cc:claude-test"}]
    engines._save_claude_models_cache(str(exe), models)
    # An update replaces the executable: its mtime changes.
    os.utime(exe, (1_000_000, 1_000_000))
    assert engines._load_claude_models_cache(str(exe)) is None
    engines._save_claude_models_cache(str(exe), models)
    real_time = engines.time.time
    monkeypatch.setattr(engines.time, "time", lambda: real_time() + engines.CLAUDE_MODELS_CACHE_TTL_S + 1)
    assert engines._load_claude_models_cache(str(exe)) is None
    assert engines._load_claude_models_cache(str(tmp_path / "other.exe")) is None
