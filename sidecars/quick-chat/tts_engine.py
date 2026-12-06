from __future__ import annotations

import asyncio
import base64
import re
from collections import OrderedDict

import edge_tts

VOICE_MAP: dict[str, str] = {
    "en": "en-US-AriaNeural",
    "en-us": "en-US-AriaNeural",
    "en-gb": "en-GB-SoniaNeural",
    "zh": "zh-TW-HsiaoChenNeural",
    "zh-tw": "zh-TW-HsiaoChenNeural",
    "zh-cn": "zh-CN-XiaoxiaoNeural",
    "ja": "ja-JP-NanamiNeural",
    "ja-jp": "ja-JP-NanamiNeural",
    "ko": "ko-KR-SunHiNeural",
    "ko-kr": "ko-KR-SunHiNeural",
    "fr": "fr-FR-DeniseNeural",
    "de": "de-DE-KatjaNeural",
    "es": "es-ES-ElviraNeural",
}

_CACHE_MAX = 64
_AUDIO_CACHE: OrderedDict[tuple[str, str, str], str] = OrderedDict()


def detect_lang(text: str, hint: str = "") -> str:
    h = (hint or "").strip().lower()
    if h in VOICE_MAP:
        return h
    if h and "-" in h and h.split("-", 1)[0] in VOICE_MAP:
        return h.split("-", 1)[0]

    # Auto-detect script if no valid hint
    if re.search(r"[\u3040-\u30ff]", text):
        return "ja-jp"
    if re.search(r"[\uac00-\ud7af]", text):
        return "ko-kr"
    cjk_count = len(re.findall(r"[\u4e00-\u9fff]", text))
    latin_count = len(re.findall(r"[A-Za-z]", text))
    if cjk_count > latin_count:
        return "zh-tw"
    return "en-us"


def pick_voice(text: str, lang_hint: str = "") -> str:
    lang = detect_lang(text, lang_hint)
    return VOICE_MAP.get(lang, "en-US-AriaNeural")


async def _synth_async(text: str, voice: str, rate: str) -> bytes:
    comm = edge_tts.Communicate(text=text, voice=voice, rate=rate)
    buf = bytearray()
    async for chunk in comm.stream():
        if chunk["type"] == "audio":
            buf.extend(chunk["data"])
    return bytes(buf)


def synthesize_data_url(text: str, lang_hint: str = "", slow: bool = False) -> dict[str, str | bool]:
    cleaned = (text or "").strip()
    if not cleaned:
        return {"ok": False, "error": "沒有可朗讀的文字"}

    voice = pick_voice(cleaned, lang_hint)
    rate = "-25%" if slow else "+0%"
    cache_key = (cleaned, voice, rate)

    if cache_key in _AUDIO_CACHE:
        _AUDIO_CACHE.move_to_end(cache_key)
        return {"ok": True, "dataUrl": _AUDIO_CACHE[cache_key], "voice": voice}

    try:
        audio_bytes = asyncio.run(_synth_async(cleaned, voice, rate))
        if not audio_bytes:
            return {"ok": False, "error": "語音合成結果為空"}
        b64 = base64.b64encode(audio_bytes).decode("ascii")
        data_url = f"data:audio/mpeg;base64,{b64}"
        _AUDIO_CACHE[cache_key] = data_url
        while len(_AUDIO_CACHE) > _CACHE_MAX:
            _AUDIO_CACHE.popitem(last=False)
        return {"ok": True, "dataUrl": data_url, "voice": voice}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}
