from __future__ import annotations

import importlib.util
import json
import logging
import os
import traceback
from pathlib import Path
from typing import Any

from storage import get_plugins_dir

log = logging.getLogger("quick-chat")

EXAMPLE_PLUGIN_FILENAME = "sysinfo_plugin.py"
EXAMPLE_PLUGIN_SOURCE = '''"""Antigravity Quick Chat 外部 Python Plugin 範例。

將任意 .py 檔案放進此 plugins/ 資料夾（檔名勿以 _ 開頭），於設定點「重新載入」即可用 /指令 呼叫。
也支援放入 .json 檔案定義 prompt / snippet 擴充包。

必要介面：
- PLUGIN: dict，包含 cmd、name、description、usage（選填 id）
- run(arg: str) -> dict | str:
    回傳 str 或結構化 dict：
    {
        "title": "標題",
        "subtitle": "副標（選填）",
        "items": [
            {"label": "欄位", "value": "內容", "mono": True, "copyable": True}
        ],
        "primaryCopy": "自動 / 主要複製值（選填）",
    }
"""

from __future__ import annotations

import os
import platform
import socket

PLUGIN = {
    "id": "ext-sysinfo",
    "cmd": "sys",
    "name": "本機環境資訊",
    "description": "查詢主機名稱、區網 IP 與系統 Proxy 設定",
    "usage": "/sys",
}


def _get_local_ip() -> str:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            return s.getsockname()[0]
    except Exception:
        return socket.gethostbyname(socket.gethostname())


def run(arg: str) -> dict:
    host = socket.gethostname()
    ip = _get_local_ip()
    proxy = (
        os.environ.get("HTTPS_PROXY")
        or os.environ.get("https_proxy")
        or os.environ.get("HTTP_PROXY")
        or os.environ.get("http_proxy")
        or "未設定"
    )
    items = [
        {"label": "主機名稱 (Hostname)", "value": host, "mono": True},
        {"label": "區網 IPv4", "value": ip, "mono": True},
        {"label": "HTTP(S) Proxy", "value": proxy, "mono": True},
        {"label": "作業系統 / Python", "value": f"{platform.system()} {platform.release()} / Python {platform.python_version()}", "mono": True},
    ]
    if arg.strip():
        items.append({"label": "傳入參數", "value": arg.strip(), "mono": True})
    return {
        "title": "本機環境資訊（Python Plugin）",
        "subtitle": host,
        "kind": "plugin",
        "items": items,
        "primaryCopy": ip,
    }
'''


class PluginManager:
    """Discovers and executes user-installed external plugins from <data_dir>/plugins/."""

    def __init__(self) -> None:
        self._py_modules: dict[str, tuple[Path, Any]] = {}
        self._meta_cache: list[dict[str, Any]] = []

    def discover(self) -> list[dict[str, Any]]:
        plugins_dir = get_plugins_dir()
        self._py_modules.clear()
        found: list[dict[str, Any]] = []

        for path in sorted(plugins_dir.iterdir()):
            if not path.is_file() or path.name.startswith(("_", ".")):
                continue
            if path.suffix.lower() == ".py":
                found.append(self._load_python_plugin(path))
            elif path.suffix.lower() == ".json":
                found.extend(self._load_json_plugin(path))

        self._meta_cache = found
        return list(found)

    def _load_python_plugin(self, path: Path) -> dict[str, Any]:
        stem = path.stem
        fallback_id = f"ext-py-{stem}"
        try:
            spec = importlib.util.spec_from_file_location(f"qc_plugin_{stem}", str(path))
            if spec is None or spec.loader is None:
                raise RuntimeError("無法建立 Python 模組規格")
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)

            meta = getattr(mod, "PLUGIN", None)
            runner = getattr(mod, "run", None)
            if not isinstance(meta, dict) or not callable(runner):
                raise ValueError("需定義 PLUGIN dict 與 run(arg) 函式")

            cmd = str(meta.get("cmd", "")).strip().lstrip("/").lower()
            if not cmd:
                raise ValueError("PLUGIN['cmd'] 不可為空")

            pid = str(meta.get("id") or fallback_id).strip()
            self._py_modules[pid] = (path, mod)
            return {
                "id": pid,
                "cmd": cmd,
                "name": str(meta.get("name") or cmd).replace("／", " / ").strip(),
                "description": str(meta.get("description") or "").replace("／", " / ").strip(),
                "usage": str(meta.get("usage") or f"/{cmd}").strip(),
                "runtime": "python",
                "fileName": path.name,
                "filePath": str(path),
                "error": None,
            }
        except Exception as exc:
            log.warning("Failed to load plugin %s: %s", path.name, exc)
            return {
                "id": fallback_id,
                "cmd": stem.lower(),
                "name": path.name,
                "description": f"載入失敗：{exc}",
                "usage": f"/{stem.lower()}",
                "runtime": "python",
                "fileName": path.name,
                "filePath": str(path),
                "error": str(exc),
            }

    def _load_json_plugin(self, path: Path) -> list[dict[str, Any]]:
        results: list[dict[str, Any]] = []
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
            entries = raw if isinstance(raw, list) else [raw]
            for idx, entry in enumerate(entries):
                if not isinstance(entry, dict):
                    continue
                cmd = str(entry.get("cmd", "")).strip().lstrip("/").lower()
                if not cmd:
                    continue
                kind = str(entry.get("kind", "snippet")).strip().lower()
                if kind not in ("prompt", "snippet"):
                    kind = "snippet"
                results.append(
                    {
                        "id": str(entry.get("id") or f"ext-json-{path.stem}-{idx}"),
                        "cmd": cmd,
                        "name": str(entry.get("name") or cmd).replace("／", " / ").strip(),
                        "description": str(entry.get("description") or "").replace("／", " / ").strip(),
                        "usage": str(entry.get("usage") or f"/{cmd}").strip(),
                        "runtime": "json",
                        "kind": kind,
                        "presetId": str(entry.get("presetId") or "casual").strip(),
                        "template": str(entry.get("template") or ""),
                        "autoCopy": bool(entry.get("autoCopy", True)),
                        "fileName": path.name,
                        "filePath": str(path),
                        "error": None,
                    }
                )
        except Exception as exc:
            log.warning("Failed to load JSON plugin %s: %s", path.name, exc)
            results.append(
                {
                    "id": f"ext-json-{path.stem}",
                    "cmd": path.stem.lower(),
                    "name": path.name,
                    "description": f"JSON 格式錯誤：{exc}",
                    "usage": f"/{path.stem.lower()}",
                    "runtime": "json",
                    "fileName": path.name,
                    "filePath": str(path),
                    "error": str(exc),
                }
            )
        return results

    def run_python_plugin(self, plugin_id: str, arg: str = "") -> dict[str, Any]:
        entry = self._py_modules.get(plugin_id)
        if entry is None:
            self.discover()
            entry = self._py_modules.get(plugin_id)
        if entry is None:
            return {
                "ok": False,
                "error": f"找不到外掛：{plugin_id}",
            }
        path, mod = entry
        try:
            out = mod.run(arg or "")
            if isinstance(out, str):
                result = {
                    "title": str(getattr(mod, "PLUGIN", {}).get("name") or path.stem),
                    "kind": "plugin",
                    "items": [{"label": "輸出結果", "value": out, "mono": True}],
                    "primaryCopy": out,
                }
            elif isinstance(out, dict):
                result = {
                    "title": str(out.get("title") or getattr(mod, "PLUGIN", {}).get("name") or path.stem),
                    "subtitle": out.get("subtitle"),
                    "kind": str(out.get("kind") or "plugin"),
                    "items": out.get("items") if isinstance(out.get("items"), list) else [],
                    "primaryCopy": out.get("primaryCopy"),
                }
            else:
                text_val = str(out)
                result = {
                    "title": str(getattr(mod, "PLUGIN", {}).get("name") or path.stem),
                    "kind": "plugin",
                    "items": [{"label": "輸出結果", "value": text_val, "mono": True}],
                    "primaryCopy": text_val,
                }
            return {"ok": True, "result": result}
        except Exception as exc:
            tb = traceback.format_exc(limit=3)
            log.warning("Plugin %s raised error: %s", plugin_id, exc)
            return {
                "ok": False,
                "error": str(exc),
                "result": {
                    "title": f"外掛執行錯誤：{path.name}",
                    "kind": "plugin",
                    "items": [
                        {
                            "label": "錯誤堆疊",
                            "value": tb.strip(),
                            "mono": True,
                            "codeLang": "text",
                            "badge": "錯誤",
                            "badgeTone": "danger",
                        }
                    ],
                },
            }

    def create_example_plugin(self) -> dict[str, Any]:
        plugins_dir = get_plugins_dir()
        target = plugins_dir / EXAMPLE_PLUGIN_FILENAME
        if not target.exists():
            target.write_text(EXAMPLE_PLUGIN_SOURCE, encoding="utf-8")
        plugins = self.discover()
        return {"ok": True, "path": str(target), "plugins": plugins}

    def open_plugins_folder(self) -> dict[str, Any]:
        plugins_dir = get_plugins_dir()
        try:
            if hasattr(os, "startfile"):
                os.startfile(str(plugins_dir))  # type: ignore[attr-defined]
            return {"ok": True, "path": str(plugins_dir)}
        except Exception as exc:
            return {"ok": False, "error": str(exc)}
