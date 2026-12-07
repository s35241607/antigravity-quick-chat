from __future__ import annotations

import copy
import json
import os
from pathlib import Path
from typing import Any

EMOJI_TO_ICON: dict[str, str] = {
    "🌐": "languages",
    "💬": "message-circle",
    "💻": "terminal",
    "✍️": "pen-line",
    "✍": "pen-line",
    "🇯🇵": "languages",
    "📚": "book-open",
    "🧠": "brain",
    "⚡": "zap",
    "🎯": "target",
    "🔍": "search",
    "✨": "sparkles",
}

DARK_SKINS = {"midnight", "sakura-night", "cyberpunk", "matcha", "espresso", "aurora"}
LIGHT_SKINS = {"sakura-light", "nordic", "cream", "mint-breeze", "lavender-mist", "sunset-peach"}
VALID_SKINS = DARK_SKINS | LIGHT_SKINS

OLD_TRANSLATE_PROMPT = (
    "你是專業的雙語翻譯助手。若使用者輸入非繁體中文，請翻譯成自然流暢的繁體中文（台灣用語）；"
    "若輸入繁體中文，請翻譯成自然道地的英文。直接給出翻譯結果，必要時可附 1 行簡短補充說明，不要廢話。"
)

NEW_TRANSLATE_PROMPT = (
    "你是專業的多語翻譯助手。若使用者輸入非繁體中文，請翻譯成自然流暢的繁體中文（台灣用語）；"
    "若輸入繁體中文，請翻譯成自然道地的英文（若使用者指定日文、韓文等語言，則譯為指定語言）。\n"
    "請嚴格依照以下標記格式回覆，不要加上多餘前言：\n"
    "1. 若使用者輸入的是「單字或短片語」，列出 1~3 個最常用譯詞，每行一項：\n"
    "[ITEM lang=語言代碼]純譯詞（不含詞性）[/ITEM] — 詞性與簡短中文說明\n"
    "範例：\n"
    "[ITEM lang=en-US]arrogance[/ITEM] — 名詞 (n.)，傲慢、自大\n"
    "[ITEM lang=en-US]arrogant[/ITEM] — 形容詞 (adj.)，傲慢的\n"
    "2. 若使用者輸入的是「完整句子或段落」，輸出主要譯文：\n"
    "[MAIN lang=語言代碼]完整自然譯文[/MAIN]\n"
    "若有另一種更口語或更正式的說法，可選附 1 行：\n"
    "[ALT lang=語言代碼]替代譯文[/ALT] — 簡短語氣說明\n"
    "3. 最後可選附 1 行精簡補充：`補充：...`（語言代碼請填 en-US、zh-TW、ja-JP、ko-KR 等）。"
)

MIN_UI_ZOOM = 70
MAX_UI_ZOOM = 150
DEFAULT_UI_ZOOM = 100

DEFAULT_SETTINGS: dict[str, Any] = {
    "hotkey": "Alt+Space",
    "translateHotkey": "Alt+Shift+T",
    "theme": "midnight",
    "uiZoom": DEFAULT_UI_ZOOM,
    "scaleWindowWithZoom": True,
    "alwaysOnTop": True,
    "hideOnBlur": True,
    "hideAfterCopy": False,
    "autoSpeakWord": True,
    "idleReclaimMinutes": 30,
    "launchAtLogin": False,
    "defaultModel": "gemini-4-hydrogen-low",
    "autoCleanConversations": True,
    "prewarmEnabled": True,
    "geminiApiKey": "",
    "activePresetId": "translate",
    "presets": [
        {
            "id": "translate",
            "name": "翻譯",
            "icon": "languages",
            "accent": "#60A5FA",
            "description": "中英日自然翻譯、語音發音與獨立複製",
            "systemPrompt": NEW_TRANSLATE_PROMPT,
            "model": "gemini-4-hydrogen-low",
            "starters": [
                "翻成自然英文：這個功能我下午會補上測試",
                "翻成繁體中文：The deployment rolled back due to a failing health check.",
                "潤飾成更專業的英文 Slack 訊息：sorry I'm late, traffic was crazy",
            ],
        },
        {
            "id": "casual",
            "name": "閒聊",
            "icon": "message-circle",
            "accent": "#A78BFA",
            "description": "日常快問快答、靈感發想",
            "systemPrompt": (
                "你是輕鬆、聰明且精簡的繁體中文聊天夥伴。請用自然好讀的方式直接回答，重點明確、不囉嗦。"
            ),
            "model": "gemini-4-hydrogen-low",
            "starters": [
                "今天晚餐不知道吃什麼，給我 5 個點子",
                "用三句話解釋什麼是量子糾纏",
                "推薦三部適合週末放鬆看的高評價電影",
            ],
        },
        {
            "id": "code",
            "name": "程式快問",
            "icon": "terminal",
            "accent": "#34D399",
            "description": "語法查詢、正規表示式、除錯速解",
            "systemPrompt": (
                "你是資深全端工程師，熟悉 Vue 3 (TypeScript)、Python (FastAPI) 與 PostgreSQL。"
                "請用繁體中文簡潔回答，優先提供可直接複製使用的程式碼範例。"
            ),
            "model": "gemini-4-hydrogen-medium",
            "starters": [
                "寫一個驗證台灣手機號碼的 Regex",
                "PostgreSQL 怎麼查目前鎖住的 query？",
                "Vue 3 watch 跟 watchEffect 什麼時候該用哪個？",
            ],
        },
    ],
}


def get_data_dir() -> Path:
    env_dir = os.environ.get("ANTIGRAVITY_EXECUTABLE_DATA_DIR")
    if env_dir:
        base = Path(env_dir)
    else:
        base = Path.home() / ".gemini" / "antigravity" / "sidecar_data" / "quick-chat" / "quick-chat" / "data"
    base.mkdir(parents=True, exist_ok=True)
    return base


def get_scratch_dir() -> Path:
    scratch = get_data_dir() / "scratch"
    scratch.mkdir(parents=True, exist_ok=True)
    return scratch


def settings_path() -> Path:
    return get_data_dir() / "settings.json"


def _migrate_preset_icons(presets: list[dict[str, Any]]) -> list[dict[str, Any]]:
    for p in presets:
        icon = str(p.get("icon", "")).strip()
        if icon in EMOJI_TO_ICON:
            p["icon"] = EMOJI_TO_ICON[icon]
        elif not icon or any(ord(ch) > 127 for ch in icon):
            p["icon"] = "sparkles"
        if p.get("id") == "translate" and p.get("systemPrompt", "").strip() == OLD_TRANSLATE_PROMPT:
            p["systemPrompt"] = NEW_TRANSLATE_PROMPT
            p["description"] = "中英日自然翻譯、語音發音與獨立複製"
    return presets


def is_light_skin(skin: str) -> bool:
    return skin in LIGHT_SKINS or skin == "light"


def clamp_ui_zoom(value: Any) -> int:
    try:
        num = float(value)
    except (TypeError, ValueError):
        return DEFAULT_UI_ZOOM
    if 0.5 <= num <= 2.0:
        num *= 100.0
    return max(MIN_UI_ZOOM, min(MAX_UI_ZOOM, int(round(num))))


def load_settings() -> dict[str, Any]:
    path = settings_path()
    data = copy.deepcopy(DEFAULT_SETTINGS)
    if path.exists():
        try:
            loaded = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                data.update(loaded)
                if data.get("theme") == "dark":
                    data["theme"] = "midnight"
                elif data.get("theme") == "light":
                    data["theme"] = "nordic"
                elif data.get("theme") not in VALID_SKINS:
                    data["theme"] = "midnight"
                data["uiZoom"] = clamp_ui_zoom(data.get("uiZoom", DEFAULT_UI_ZOOM))
                data["scaleWindowWithZoom"] = bool(data.get("scaleWindowWithZoom", True))
                if not data.get("presets"):
                    data["presets"] = copy.deepcopy(DEFAULT_SETTINGS["presets"])
                else:
                    data["presets"] = _migrate_preset_icons(data["presets"])
        except Exception:
            pass
    return data


def save_settings(settings: dict[str, Any]) -> dict[str, Any]:
    if isinstance(settings.get("presets"), list):
        settings["presets"] = _migrate_preset_icons(settings["presets"])
    if settings.get("theme") not in VALID_SKINS:
        settings["theme"] = "midnight"
    settings["uiZoom"] = clamp_ui_zoom(settings.get("uiZoom", DEFAULT_UI_ZOOM))
    settings["scaleWindowWithZoom"] = bool(settings.get("scaleWindowWithZoom", True))
    path = settings_path()
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(settings, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)
    return settings
