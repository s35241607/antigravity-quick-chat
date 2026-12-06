import { ref } from 'vue'

export const playingKey = ref<string | null>(null)
export const loadingKey = ref<string | null>(null)

let currentAudio: HTMLAudioElement | null = null

export function stopSpeaking(): void {
  if (currentAudio) {
    try {
      currentAudio.pause()
      currentAudio.currentTime = 0
    } catch {
      // ignore
    }
    currentAudio = null
  }
  if (typeof window !== 'undefined' && 'speechSynthesis' in window) {
    try {
      window.speechSynthesis.cancel()
    } catch {
      // ignore
    }
  }
  playingKey.value = null
  loadingKey.value = null
}

function fallbackBrowserSpeak(key: string, text: string, lang: string, slow: boolean): void {
  if (typeof window === 'undefined' || !('speechSynthesis' in window)) {
    playingKey.value = null
    return
  }
  try {
    window.speechSynthesis.cancel()
    const utter = new SpeechSynthesisUtterance(text)
    utter.lang = lang || (/[\u4e00-\u9fff]/.test(text) ? 'zh-TW' : 'en-US')
    utter.rate = slow ? 0.78 : 1.0
    utter.onstart = () => {
      playingKey.value = key
    }
    utter.onend = () => {
      if (playingKey.value === key) playingKey.value = null
    }
    utter.onerror = () => {
      if (playingKey.value === key) playingKey.value = null
    }
    playingKey.value = key
    window.speechSynthesis.speak(utter)
  } catch {
    playingKey.value = null
  }
}

export async function toggleSpeak(
  key: string,
  text: string,
  lang = '',
  slow = false
): Promise<void> {
  const clean = (text || '').trim()
  if (!clean) return

  if (playingKey.value === key || loadingKey.value === key) {
    stopSpeaking()
    return
  }

  stopSpeaking()
  loadingKey.value = key

  if (window.pywebview?.api?.synthesize_speech) {
    try {
      const res = await window.pywebview.api.synthesize_speech(clean, lang, slow)
      if (loadingKey.value !== key) return // cancelled while loading
      loadingKey.value = null

      if (res.ok && res.dataUrl) {
        const audio = new Audio(res.dataUrl)
        currentAudio = audio
        playingKey.value = key
        audio.onended = () => {
          if (playingKey.value === key) playingKey.value = null
          if (currentAudio === audio) currentAudio = null
        }
        audio.onerror = () => {
          if (playingKey.value === key) playingKey.value = null
          if (currentAudio === audio) currentAudio = null
          fallbackBrowserSpeak(key, clean, lang, slow)
        }
        await audio.play()
        return
      }
    } catch {
      if (loadingKey.value !== key) return
      loadingKey.value = null
    }
  } else {
    loadingKey.value = null
  }

  fallbackBrowserSpeak(key, clean, lang, slow)
}
