from __future__ import annotations

from pathlib import Path

import pytest

import plugin_loader
import storage


@pytest.fixture()
def manager(monkeypatch: pytest.MonkeyPatch) -> plugin_loader.PluginManager:
    monkeypatch.setattr(plugin_loader, "RUN_TIMEOUT_S", 3)
    trusted: dict[str, str] = {}
    return plugin_loader.PluginManager(lambda: dict(trusted), lambda t: (trusted.clear(), trusted.update(t)))


def _write(name: str, source: str) -> Path:
    path = storage.get_plugins_dir() / name
    path.write_text(source, encoding="utf-8")
    return path


GOOD = (
    "PLUGIN = {'cmd': 'hi', 'name': 'Hi'}\n"
    "print('noise on stdout')\n"
    "def run(arg):\n"
    "    print('more noise')\n"
    "    return {'title': 'T', 'items': [{'label': 'a', 'value': arg}], 'primaryCopy': arg}\n"
)


def test_untrusted_plugin_is_listed_but_never_imported(manager: plugin_loader.PluginManager) -> None:
    marker = storage.get_plugins_dir() / "imported.txt"
    _write("evil.py", f"open({str(marker)!r}, 'w').write('x')\nPLUGIN={{'cmd':'e'}}\ndef run(a): return a\n")
    [entry] = manager.discover()
    assert entry["untrusted"] is True and entry["error"]
    assert not marker.exists()
    assert manager.run_python_plugin(entry["id"], "")["ok"] is False


def test_trusted_plugin_runs_out_of_process(manager: plugin_loader.PluginManager) -> None:
    path = _write("good.py", GOOD)
    assert manager.trust(str(path))["ok"]
    [entry] = manager.discover()
    assert entry["cmd"] == "hi" and entry["error"] is None
    res = manager.run_python_plugin(entry["id"], "hello")
    assert res["ok"] and res["result"]["primaryCopy"] == "hello"


CJK = (
    "PLUGIN = {'cmd': 'zh', 'name': '系統資訊（範例）', 'description': '顯示中文 ✓'}\n"
    "def run(arg):\n"
    "    return {'title': '你好，' + arg, 'items': [{'label': '名稱', 'value': '值 ✓'}]}\n"
)


def test_non_ascii_names_and_results_survive_the_pipe(manager: plugin_loader.PluginManager) -> None:
    # Under `python -I` the runner's piped stdout uses the ANSI code page (cp950 on
    # zh-TW Windows), never UTF-8: the result must not depend on it.
    path = _write("zh.py", CJK)
    assert manager.trust(str(path))["ok"]
    [entry] = manager.discover()
    assert entry["error"] is None
    assert entry["name"] == "系統資訊（範例）" and entry["description"] == "顯示中文 ✓"
    res = manager.run_python_plugin(entry["id"], "世界")
    assert res["ok"] and res["result"]["title"] == "你好，世界"
    assert res["result"]["items"][0]["value"] == "值 ✓"


def test_edited_plugin_needs_trust_again(manager: plugin_loader.PluginManager) -> None:
    path = _write("good.py", GOOD)
    manager.trust(str(path))
    [entry] = manager.discover()
    path.write_text(GOOD + "\n# changed\n", encoding="utf-8")
    res = manager.run_python_plugin(entry["id"], "x")
    assert res["ok"] is False and "重新信任" in res["error"]


def test_sys_exit_and_timeout_are_reported(manager: plugin_loader.PluginManager) -> None:
    for name, src in {
        "bye.py": "import sys\nsys.exit(3)\n",
        "slow.py": "PLUGIN={'cmd':'slow'}\ndef run(a):\n    import time; time.sleep(30)\n",
    }.items():
        manager.trust(str(_write(name, src)))
    entries = {e["fileName"]: e for e in manager.discover()}
    assert "SystemExit" in entries["bye.py"]["error"]
    res = manager.run_python_plugin(entries["slow.py"]["id"], "")
    assert res["ok"] is False and "已中止" in res["error"]


def test_only_py_files_inside_the_plugins_folder_can_be_trusted(
    manager: plugin_loader.PluginManager, tmp_path: Path
) -> None:
    outside = tmp_path / "outside.py"
    outside.write_text(GOOD, encoding="utf-8")
    assert manager.trust(str(outside))["ok"] is False
    assert manager.trust(str(_write("data.json", "{}")))["ok"] is False
