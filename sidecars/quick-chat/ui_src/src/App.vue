<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, reactive, ref, watch } from 'vue'
import {
  ArrowUp,
  Check,
  ChevronDown,
  Copy,
  CornerDownLeft,
  Eraser,
  ExternalLink,
  Globe,
  ImagePlus,
  Minus,
  Moon,
  Palette,
  Pin,
  PinOff,
  Plus,
  Puzzle,
  RefreshCw,
  Settings,
  Sun,
  Terminal,
  Wrench,
  X,
  Zap,
} from 'lucide-vue-next'
import MessageBubble from './components/MessageBubble.vue'
import PresetIcon from './components/PresetIcon.vue'
import SelectionActionBar from './components/SelectionActionBar.vue'
import SettingsModal from './components/SettingsModal.vue'
import {
  LOCAL_SLASH_COMMANDS,
  buildCalcResult,
  detectInstantSuggestions,
  expandPluginTemplate,
  runLocalSlashCommand,
} from './utils/localTools'
import { parseTranslation } from './utils/translationParser'
import { stopSpeaking, toggleSpeak } from './utils/tts'
import {
  DEFAULT_SELECTION_ACTIONS,
  DEFAULT_WEB_SHORTCUTS,
  resolveShortcutUrl,
} from './utils/webShortcuts'
import {
  THEME_SKINS,
  type AppSettings,
  type ChatMessage,
  type CustomSlashPlugin,
  type ExternalPluginMeta,
  type HostActionPayload,
  type ImageAttachment,
  type InstantSuggestion,
  type LocalToolResult,
  type ModelOption,
  type Preset,
  type QuotaGroup,
  type SelectionAction,
  type StreamEventPayload,
  type ThemeSkin,
  type WebShortcut,
} from './types'

const MIN_ZOOM = 70
const MAX_ZOOM = 150

const defaultSettings: AppSettings = {
  hotkey: 'Alt+Space',
  translateHotkey: 'Alt+E',
  selectionActionMode: 'tooltip',
  theme: 'midnight',
  uiZoom: 100,
  scaleWindowWithZoom: true,
  alwaysOnTop: true,
  hideOnBlur: true,
  hideAfterCopy: false,
  autoSpeakWord: true,
  idleReclaimMinutes: 30,
  launchAtLogin: false,
  defaultModel: 'gemini-4-hydrogen-low',
  autoCleanConversations: true,
  prewarmEnabled: true,
  geminiApiKey: '',
  activePresetId: 'translate',
  webShortcuts: JSON.parse(JSON.stringify(DEFAULT_WEB_SHORTCUTS)),
  selectionActions: JSON.parse(JSON.stringify(DEFAULT_SELECTION_ACTIONS)),
  disabledLocalTools: [],
  customPlugins: [],
  presets: [
    {
      id: 'translate',
      name: '翻譯',
      icon: 'languages',
      accent: '#60A5FA',
      description: '中英日自然翻譯、語音發音與獨立複製',
      systemPrompt:
        '你是專業的多語翻譯助手。若使用者輸入非繁體中文，請翻譯成自然流暢的繁體中文（台灣用語）；若輸入繁體中文，請翻譯成自然道地的英文。',
      model: 'gemini-4-hydrogen-low',
      starters: [
        '翻成自然英文：這個功能我下午會補上測試',
        '翻成繁體中文：The deployment rolled back due to a failing health check.',
        "潤飾成更專業的英文 Slack 訊息：sorry I'm late, traffic was crazy",
      ],
    },
    {
      id: 'casual',
      name: '閒聊',
      icon: 'message-circle',
      accent: '#A78BFA',
      description: '日常快問快答、靈感發想',
      systemPrompt:
        '你是輕鬆、聰明且精簡的繁體中文聊天夥伴。請用自然好讀的方式直接回答，重點明確、不囉嗦。',
      model: 'gemini-4-hydrogen-low',
      starters: [
        '今天晚餐不知道吃什麼，給我 5 個點子',
        '用三句話解釋什麼是量子糾纏',
        '推薦三部適合週末放鬆看的高評價電影',
      ],
    },
    {
      id: 'code',
      name: '程式快問',
      icon: 'terminal',
      accent: '#34D399',
      description: '語法查詢、正規表示式、除錯速解',
      systemPrompt:
        '你是資深全端工程師，偏好 Vue 3 (TypeScript)、Python (FastAPI) 與 PostgreSQL。請用繁體中文簡潔回答，優先提供可直接複製使用的程式碼範例。',
      model: 'gemini-4-hydrogen-medium',
      starters: [
        '寫一個驗證台灣手機號碼的 Regex',
        'PostgreSQL 怎麼查目前鎖住的 query？',
        'Vue 3 watch 跟 watchEffect 什麼時候該用哪個？',
      ],
    },
  ],
}

const settings = ref<AppSettings>(JSON.parse(JSON.stringify(defaultSettings)))
const models = ref<ModelOption[]>([
  { slug: 'gemini-4-hydrogen-low', label: 'Gemini 4 Hydrogen (Low)' },
  { slug: 'gemini-4-hydrogen-medium', label: 'Gemini 4 Hydrogen (Medium)' },
  { slug: 'gemini-4-neon-medium', label: 'Gemini 4 Neon (Medium)' },
  { slug: 'gemini-4-neon-high', label: 'Gemini 4 Neon (High)' },
])
const quotaGroups = ref<QuotaGroup[]>([])
const externalPlugins = ref<ExternalPluginMeta[]>([])
const pluginsDir = ref('')
const refreshingQuota = ref(false)
let lastQuotaFetchAt = 0

const messagesByPreset = reactive<Record<string, ChatMessage[]>>({})
const streamingByPreset = reactive<Record<string, boolean>>({})
const warmStateByPreset = reactive<Record<string, 'idle' | 'warming' | 'warm'>>({})
const modelOverrideByPreset = reactive<Record<string, string>>({})
const historyByPreset = reactive<Record<string, string[]>>({})
const historyCursorByPreset = reactive<Record<string, number>>({})

const inputText = ref('')
const pendingImages = ref<ImageAttachment[]>([])
const isMultiline = ref(false)
const isDraggingFile = ref(false)
const showSettings = ref(false)
const showModelMenu = ref(false)
const showSkinMenu = ref(false)
const zoomPreviewDirty = ref(false)
let zoomPersistTimer: number | null = null
const pendingSelection = ref('')
const hasPrevWindow = ref(true)
const slashActiveIdx = ref(0)
const slashPaletteRef = ref<HTMLElement | null>(null)
let lastSlashPointer = { x: -1, y: -1 }
const hotkeyError = ref<string | null>(null)
const translateHotkeyError = ref<string | null>(null)
const needsLogin = ref(false)
const toastText = ref('')
const chatScrollRef = ref<HTMLElement | null>(null)
const textareaRef = ref<HTMLTextAreaElement | null>(null)
const fileInputRef = ref<HTMLInputElement | null>(null)
const previewImageSrc = ref<string | null>(null)

function openImagePreview(src: string) {
  previewImageSrc.value = src
}

function closeImagePreview() {
  previewImageSrc.value = null
  focusInput()
}

// The native file picker steals focus; tell the host so hide-on-blur doesn't
// close the window while the user is choosing a file.
function openFilePicker() {
  const input = fileInputRef.value
  if (!input) return
  let finished = false
  const done = () => {
    if (finished) return
    finished = true
    window.removeEventListener('focus', done)
    input.removeEventListener('cancel', done)
    input.removeEventListener('change', done)
    window.pywebview?.api?.set_file_dialog_open?.(false)
    focusInput()
  }
  window.pywebview?.api?.set_file_dialog_open?.(true)
  input.addEventListener('cancel', done)
  input.addEventListener('change', done)
  window.addEventListener('focus', done)
  input.click()
}

const activePreset = computed<Preset>(() => {
  return (
    settings.value.presets.find((p) => p.id === settings.value.activePresetId) ||
    settings.value.presets[0]
  )
})

const currentMessages = computed<ChatMessage[]>(() => {
  const pid = activePreset.value?.id || 'default'
  if (!messagesByPreset[pid]) messagesByPreset[pid] = []
  return messagesByPreset[pid]
})

const isStreaming = computed(() => Boolean(streamingByPreset[activePreset.value?.id || '']))
const isApiFastMode = computed(() => Boolean(settings.value.geminiApiKey?.trim()))

const activeModelSlug = computed(() => {
  const pid = activePreset.value?.id || ''
  return modelOverrideByPreset[pid] || activePreset.value?.model || settings.value.defaultModel
})

const activeModelLabel = computed(() => {
  if (isApiFastMode.value) return 'API Flash (極速)'
  const found = models.value.find((m) => m.slug === activeModelSlug.value)
  if (!found) return activeModelSlug.value
  return found.label.replace(/^Gemini 4 /, 'G4 ').replace(/^Claude /, '')
})

const activeSkin = computed(() => {
  return THEME_SKINS.find((s) => s.id === settings.value.theme) || THEME_SKINS[0]
})

const darkSkins = computed(() => THEME_SKINS.filter((s) => !s.isLight))
const lightSkins = computed(() => THEME_SKINS.filter((s) => s.isLight))

const activeQuotaGroup = computed<QuotaGroup | null>(() => {
  if (!quotaGroups.value.length) return null
  const isClaude = activeModelSlug.value.toLowerCase().includes('claude')
  return (
    quotaGroups.value.find((g) =>
      isClaude ? /claude|gpt/i.test(g.name) : /gemini/i.test(g.name)
    ) || quotaGroups.value[0]
  )
})

const activeQuotaPercent = computed<number | null>(() => {
  const grp = activeQuotaGroup.value
  if (!grp) return null
  const fiveH = grp.buckets.find((b) => b.window === '5h')
  const weekly = grp.buckets.find((b) => b.window === 'weekly')
  if (fiveH?.percent != null && weekly?.percent != null) {
    return Math.min(fiveH.percent, weekly.percent)
  }
  return fiveH?.percent ?? weekly?.percent ?? null
})

function quotaTone(pct: number | null): string {
  if (pct == null) return 'var(--skin-accent)'
  if (pct <= 20) return 'var(--danger)'
  if (pct <= 50) return 'var(--warning)'
  return 'var(--success)'
}

function formatResetTime(iso: string): string {
  if (!iso || iso.startsWith('1970-')) return '未開始消耗'
  try {
    const dt = new Date(iso)
    const now = Date.now()
    const diffMs = dt.getTime() - now
    if (diffMs <= 0) return '即將重置'
    const mins = Math.round(diffMs / 60000)
    if (mins < 60) return `${mins} 分後重置`
    const hrs = Math.floor(mins / 60)
    const remM = mins % 60
    if (hrs < 24) return `${hrs}h ${remM}m 後重置`
    const days = Math.floor(hrs / 24)
    return `${days} 天 ${hrs % 24}h 後重置`
  } catch {
    return ''
  }
}

async function handleRefreshQuota() {
  if (!window.pywebview?.api?.refresh_quota || refreshingQuota.value) return
  refreshingQuota.value = true
  try {
    const groups = await window.pywebview.api.refresh_quota()
    if (groups && groups.length) {
      quotaGroups.value = groups
      lastQuotaFetchAt = Date.now()
    }
  } finally {
    refreshingQuota.value = false
  }
}

function clampZoom(val: unknown): number {
  const num = Number(val)
  if (Number.isNaN(num)) return 100
  const pct = num >= 0.5 && num <= 2.0 ? Math.round(num * 100) : Math.round(num)
  return Math.max(MIN_ZOOM, Math.min(MAX_ZOOM, pct))
}

function applyZoom(zoomPct?: number) {
  const pct = clampZoom(zoomPct ?? settings.value.uiZoom ?? 100)
  document.documentElement.style.zoom = String(pct / 100)
}

function setZoom(nextZoom: number, showFeedback = true) {
  const clamped = clampZoom(nextZoom)
  const changed = clamped !== settings.value.uiZoom
  settings.value.uiZoom = clamped
  applyZoom(clamped)
  if (showFeedback) {
    showToast(`介面縮放：${clamped}%`)
  }
  if (!changed && !zoomPreviewDirty.value) return
  if (window.pywebview?.api?.set_zoom) {
    // Immediately resize native window without disk I/O, then debounce persistence.
    window.pywebview.api.set_zoom(clamped, settings.value.scaleWindowWithZoom, false)
    if (zoomPersistTimer !== null) {
      window.clearTimeout(zoomPersistTimer)
    }
    zoomPersistTimer = window.setTimeout(() => {
      zoomPersistTimer = null
      window.pywebview?.api?.set_zoom(
        settings.value.uiZoom,
        settings.value.scaleWindowWithZoom,
        true
      )
    }, 220)
  }
}

function adjustZoom(delta: number) {
  setZoom((settings.value.uiZoom || 100) + delta)
}

function resetZoom() {
  setZoom(100)
}

function handlePreviewTheme(skinId: ThemeSkin) {
  document.documentElement.setAttribute('data-theme', skinId)
  window.pywebview?.api?.preview_theme(skinId)
}

function handlePreviewZoom(zoom: number, scaleWindow: boolean) {
  zoomPreviewDirty.value = true
  applyZoom(zoom)
  window.pywebview?.api?.preview_zoom?.(zoom, scaleWindow)
}

function handleCloseSettings() {
  showSettings.value = false
  // Revert previewed theme and zoom back to saved values if user cancelled
  applyTheme()
  window.pywebview?.api?.preview_theme(settings.value.theme)
  if (zoomPreviewDirty.value) {
    zoomPreviewDirty.value = false
    applyZoom(settings.value.uiZoom)
    window.pywebview?.api?.preview_zoom?.(
      settings.value.uiZoom,
      settings.value.scaleWindowWithZoom
    )
  }
  focusInput()
}

const statusLabel = computed(() => {
  if (isStreaming.value) return '回覆中…'
  if (isApiFastMode.value) return '極速模式'
  const st = warmStateByPreset[activePreset.value?.id || '']
  if (st === 'warming') return '預熱快取中…'
  if (st === 'warm') return '快取就緒'
  return 'Quick Chat'
})

const hotkeyParts = computed(() =>
  (settings.value.hotkey || 'Alt+Space').split('+').map((s) => s.trim())
)

interface SlashPaletteItem {
  id: string
  kind: 'web' | 'tool' | 'plugin' | 'builtin'
  cmd: string
  title: string
  subtitle: string
  shortcut?: WebShortcut
  customPlugin?: CustomSlashPlugin
  externalPlugin?: ExternalPluginMeta
  needsArg?: boolean
}

const parsedSlash = computed(() => {
  const raw = inputText.value.trimStart()
  if (!raw.startsWith('/')) return null
  const spaceIdx = raw.search(/\s/)
  const cmd = (spaceIdx === -1 ? raw.slice(1) : raw.slice(1, spaceIdx)).toLowerCase()
  const arg = spaceIdx === -1 ? '' : raw.slice(spaceIdx + 1)
  return { cmd, arg, hasSpace: spaceIdx !== -1 }
})

const disabledToolSet = computed(
  () => new Set((settings.value.disabledLocalTools || []).map((d) => d.toLowerCase()))
)

const enabledLocalTools = computed(() =>
  LOCAL_SLASH_COMMANDS.filter((t) => !disabledToolSet.value.has(t.cmd))
)

const enabledCustomPlugins = computed(() =>
  (settings.value.customPlugins || []).filter((p) => p.enabled && p.cmd.trim())
)

const enabledExternalPlugins = computed(() =>
  externalPlugins.value.filter(
    (p) => !p.error && p.cmd.trim() && !disabledToolSet.value.has(p.id.toLowerCase())
  )
)

const slashPaletteItems = computed<SlashPaletteItem[]>(() => {
  const parsed = parsedSlash.value
  if (!parsed) return []
  const { cmd, arg, hasSpace } = parsed
  const shortcuts = settings.value.webShortcuts || []
  const items: SlashPaletteItem[] = []

  const stripCmdUsage = (usage: string) => usage.replace(/^\/\S+\s*/, '').trim()

  // If user already typed "/cmd arg", narrow to exact command match
  if (hasSpace && cmd) {
    const exactWeb = shortcuts.find((s) => s.keyword.toLowerCase() === cmd)
    if (exactWeb) {
      return [
        {
          id: `web-${exactWeb.id}`,
          kind: 'web',
          cmd: exactWeb.keyword,
          title: exactWeb.name,
          subtitle: resolveShortcutUrl(exactWeb, arg),
          shortcut: exactWeb,
        },
      ]
    }
    const exactCustom = enabledCustomPlugins.value.find((p) => p.cmd.toLowerCase() === cmd)
    if (exactCustom) {
      return [
        {
          id: `plug-${exactCustom.id}`,
          kind: 'plugin',
          cmd: exactCustom.cmd,
          title: exactCustom.name,
          subtitle: exactCustom.description || (exactCustom.kind === 'prompt' ? '自訂 AI 指令' : '本地文字片段'),
          customPlugin: exactCustom,
        },
      ]
    }
    const exactExt = enabledExternalPlugins.value.find((p) => p.cmd.toLowerCase() === cmd)
    if (exactExt) {
      return [
        {
          id: `ext-${exactExt.id}`,
          kind: 'plugin',
          cmd: exactExt.cmd,
          title: exactExt.name,
          subtitle: exactExt.description || `${exactExt.fileName}`,
          externalPlugin: exactExt,
        },
      ]
    }
    const exactTool = enabledLocalTools.value.find((t) => t.cmd === cmd)
    if (exactTool) {
      return [
        {
          id: `tool-${exactTool.cmd}`,
          kind: 'tool',
          cmd: exactTool.cmd,
          title: stripCmdUsage(exactTool.usage),
          subtitle: exactTool.description,
        },
      ]
    }
    return []
  }

  // 1. Web shortcuts
  for (const sc of shortcuts) {
    const kw = sc.keyword.toLowerCase()
    if (!cmd || kw.includes(cmd) || sc.name.toLowerCase().includes(cmd)) {
      items.push({
        id: `web-${sc.id}`,
        kind: 'web',
        cmd: sc.keyword,
        title: sc.name,
        subtitle: resolveShortcutUrl(sc, arg),
        shortcut: sc,
      })
    }
  }

  // 2. Custom & External Plugins
  for (const p of enabledCustomPlugins.value) {
    const kw = p.cmd.toLowerCase()
    if (
      !cmd ||
      kw.includes(cmd) ||
      p.name.toLowerCase().includes(cmd) ||
      p.description.toLowerCase().includes(cmd)
    ) {
      items.push({
        id: `plug-${p.id}`,
        kind: 'plugin',
        cmd: p.cmd,
        title: p.name,
        subtitle: p.description || (p.kind === 'prompt' ? '自訂 AI 指令' : '本地文字片段'),
        customPlugin: p,
        needsArg: p.kind === 'prompt' && /\{\{input\}\}|\{input\}/i.test(p.template),
      })
    }
  }
  for (const ext of enabledExternalPlugins.value) {
    const kw = ext.cmd.toLowerCase()
    if (
      !cmd ||
      kw.includes(cmd) ||
      ext.name.toLowerCase().includes(cmd) ||
      ext.description.toLowerCase().includes(cmd)
    ) {
      items.push({
        id: `ext-${ext.id}`,
        kind: 'plugin',
        cmd: ext.cmd,
        title: ext.name,
        subtitle: ext.description || ext.fileName,
        externalPlugin: ext,
      })
    }
  }

  // 3. Enabled built-in local tools
  const noArgCmds = new Set(['ts', 'uuid', 'pass'])
  for (const t of enabledLocalTools.value) {
    if (!cmd || t.cmd.includes(cmd) || t.description.toLowerCase().includes(cmd)) {
      items.push({
        id: `tool-${t.cmd}`,
        kind: 'tool',
        cmd: t.cmd,
        title: stripCmdUsage(t.usage),
        subtitle: t.description,
        needsArg: !noArgCmds.has(t.cmd),
      })
    }
  }

  // 4. Built-in /clear
  if (!cmd || 'clear'.includes(cmd)) {
    items.push({
      id: 'builtin-clear',
      kind: 'builtin',
      cmd: 'clear',
      title: '清空目前對話',
      subtitle: `清空「${activePreset.value.name}」並重設上下文`,
    })
  }

  return items
})

watch(slashPaletteItems, () => {
  slashActiveIdx.value = 0
  nextTick(() => {
    if (slashPaletteRef.value) slashPaletteRef.value.scrollTop = 0
  })
})

watch(slashActiveIdx, () => {
  nextTick(() => {
    const container = slashPaletteRef.value
    if (!container) return
    const activeEl = container.querySelector<HTMLElement>('.slash-row.active')
    if (!activeEl) return
    const cTop = container.scrollTop
    const cBottom = cTop + container.clientHeight
    const elTop = activeEl.offsetTop
    const elBottom = elTop + activeEl.offsetHeight
    if (elTop < cTop + 4) {
      container.scrollTop = Math.max(0, elTop - 5)
    } else if (elBottom > cBottom - 4) {
      container.scrollTop = elBottom - container.clientHeight + 5
    }
  })
})

function handleSlashMouseMove(idx: number, e: MouseEvent) {
  if (e.clientX === lastSlashPointer.x && e.clientY === lastSlashPointer.y) return
  lastSlashPointer = { x: e.clientX, y: e.clientY }
  if (slashActiveIdx.value !== idx) {
    slashActiveIdx.value = idx
  }
}

const instantSuggestions = computed<InstantSuggestion[]>(() => {
  if (slashPaletteItems.value.length > 0) return []
  return detectInstantSuggestions(
    inputText.value,
    settings.value.webShortcuts || [],
    settings.value.disabledLocalTools || []
  )
})

const canSend = computed(() =>
  Boolean(inputText.value.trim() || pendingImages.value.length > 0)
)

function selectModel(slug: string) {
  const pid = activePreset.value?.id || ''
  modelOverrideByPreset[pid] = slug
  showModelMenu.value = false
  warmStateByPreset[pid] = 'idle'
  window.pywebview?.api.clear_session(pid)
  showToast('已切換模型')
  focusInput()
}

async function selectSkin(skinId: ThemeSkin) {
  settings.value.theme = skinId
  showSkinMenu.value = false
  applyTheme()
  if (window.pywebview?.api) {
    await window.pywebview.api.save_settings(settings.value)
  }
  const meta = THEME_SKINS.find((s) => s.id === skinId)
  if (meta) showToast(`已切換「${meta.name}」`)
  focusInput()
}

function showToast(msg: string) {
  toastText.value = msg
  window.setTimeout(() => {
    if (toastText.value === msg) toastText.value = ''
  }, 1700)
}

function applyTheme() {
  document.documentElement.setAttribute('data-theme', settings.value.theme || 'midnight')
}

watch(
  () => settings.value.theme,
  () => applyTheme(),
  { immediate: true }
)

watch(
  () => settings.value.uiZoom,
  () => applyZoom(),
  { immediate: true }
)

function scrollToBottom(force = false) {
  nextTick(() => {
    const el = chatScrollRef.value
    if (!el) return
    const nearBottom = el.scrollHeight - el.scrollTop - el.clientHeight < 140
    if (force || nearBottom) {
      el.scrollTop = el.scrollHeight
    }
  })
}

function resizeTextarea() {
  nextTick(() => {
    const el = textareaRef.value
    if (!el) return
    el.style.height = '22px'
    const nextH = Math.min(Math.max(el.scrollHeight, 22), 136)
    el.style.height = `${nextH}px`
    isMultiline.value = nextH > 26
  })
}

function focusInput() {
  nextTick(() => {
    textareaRef.value?.focus()
  })
}

function selectPreset(id: string) {
  settings.value.activePresetId = id
  showModelMenu.value = false
  showSkinMenu.value = false
  scrollToBottom(true)
  focusInput()
  if (
    window.pywebview?.api &&
    warmStateByPreset[id] !== 'warm' &&
    warmStateByPreset[id] !== 'warming'
  ) {
    window.pywebview.api.prewarm_preset(id, modelOverrideByPreset[id] || '')
  }
}

function addImageFile(file: File) {
  if (!file.type.startsWith('image/')) return
  if (pendingImages.value.length >= 3) {
    showToast('單次最多附加 3 張圖片')
    return
  }
  const reader = new FileReader()
  reader.onload = () => {
    const dataUrl = String(reader.result || '')
    if (!dataUrl) return
    pendingImages.value.push({
      id: `img-${Date.now()}-${Math.random().toString(36).slice(2, 5)}`,
      dataUrl,
      name: file.name || 'screenshot.png',
    })
    focusInput()
  }
  reader.readAsDataURL(file)
}

function handlePaste(e: ClipboardEvent) {
  const items = e.clipboardData?.items
  if (!items) return
  for (const item of items) {
    if (item.type.startsWith('image/')) {
      const file = item.getAsFile()
      if (file) {
        e.preventDefault()
        addImageFile(file)
      }
    }
  }
}

function handleFileInputChange(e: Event) {
  const input = e.target as HTMLInputElement
  if (!input.files) return
  for (const file of input.files) {
    addImageFile(file)
  }
  input.value = ''
}

// Only external file drags show the "drop image" overlay; in-app drags (e.g.
// reordering selection-action chips in Settings) must not trigger it.
function handleDragOver(e: DragEvent) {
  isDraggingFile.value = Array.from(e.dataTransfer?.types || []).includes('Files')
}

function handleDrop(e: DragEvent) {
  isDraggingFile.value = false
  const files = e.dataTransfer?.files
  if (!files) return
  for (const file of files) {
    if (file.type.startsWith('image/')) {
      addImageFile(file)
    }
  }
}

function removePendingImage(id: string) {
  pendingImages.value = pendingImages.value.filter((img) => img.id !== id)
}

async function handleClear() {
  stopSpeaking()
  const pid = activePreset.value.id
  messagesByPreset[pid] = []
  streamingByPreset[pid] = false
  warmStateByPreset[pid] = 'idle'
  inputText.value = ''
  pendingImages.value = []
  resizeTextarea()
  if (window.pywebview?.api) {
    await window.pywebview.api.clear_session(pid)
  }
  showToast(`已清空「${activePreset.value.name}」`)
  focusInput()
}

async function openExternalUrl(url: string, label = '網頁') {
  if (!url) return
  if (window.pywebview?.api?.open_url) {
    const res = await window.pywebview.api.open_url(url)
    if (!res.ok) {
      showToast(res.error || '無法開啟網址')
      return
    }
  } else {
    window.open(url, '_blank', 'noopener')
  }
  showToast(`已開啟「${label}」`)
  if (!settings.value.alwaysOnTop) {
    window.setTimeout(() => handleHide(), 120)
  }
}

function appendLocalToolCard(userLabel: string, result: LocalToolResult) {
  const pid = activePreset.value.id
  if (!messagesByPreset[pid]) messagesByPreset[pid] = []
  messagesByPreset[pid].push(
    {
      id: `u-tool-${Date.now()}`,
      role: 'user',
      content: userLabel,
      actionLabel: '本地工具',
      timestamp: Date.now(),
    },
    {
      id: `a-tool-${Date.now()}-${Math.random().toString(36).slice(2, 5)}`,
      role: 'assistant',
      content: result.primaryCopy || '',
      toolResult: result,
      timestamp: Date.now(),
    }
  )
  scrollToBottom(true)
}

async function handleInstantOpen(s: InstantSuggestion) {
  if (!s.url) return
  await openExternalUrl(s.url, s.badge)
  inputText.value = ''
  resizeTextarea()
}

async function handleInstantCopy(s: InstantSuggestion) {
  if (!s.copyValue) return
  await handleCopy(s.copyValue)
  showToast(`已複製 ${s.badge}`)
  if (settings.value.hideAfterCopy) {
    window.setTimeout(() => handleHide(), 120)
  }
}

function handleInstantExpand(s: InstantSuggestion) {
  if (!s.toolResult) return
  appendLocalToolCard(inputText.value.trim(), s.toolResult)
  inputText.value = ''
  resizeTextarea()
  focusInput()
}

async function runCustomSlashPlugin(
  plugin: { name: string; cmd: string; kind: 'prompt' | 'snippet'; presetId?: string; template: string; autoCopy?: boolean },
  arg: string
) {
  const expanded = expandPluginTemplate(plugin.template || '', arg)
  inputText.value = ''
  resizeTextarea()

  if (plugin.kind === 'snippet') {
    const res: LocalToolResult = {
      title: plugin.name,
      subtitle: `/${plugin.cmd}`,
      kind: 'plugin',
      items: [
        {
          label: '文字片段',
          value: expanded,
          mono: true,
          codeLang: expanded.includes('\n') ? 'text' : undefined,
        },
      ],
      primaryCopy: expanded,
    }
    appendLocalToolCard(`/${plugin.cmd}${arg.trim() ? ' ' + arg.trim() : ''}`, res)
    if (plugin.autoCopy !== false && expanded) {
      await handleCopy(expanded)
      showToast(`已複製「${plugin.name}」`)
    }
    focusInput()
    return
  }

  // Prompt plugin -> run on target preset via AI
  const targetPreset = settings.value.presets.find((p) => p.id === plugin.presetId)
  if (targetPreset) {
    selectPreset(targetPreset.id)
  }
  nextTick(() => {
    handleSend(expanded, {
      displayContent: arg.trim() || `/${plugin.cmd}`,
      actionLabel: plugin.name,
    })
  })
}

async function runExternalSlashPlugin(ext: ExternalPluginMeta, arg: string) {
  if (ext.runtime === 'json') {
    await runCustomSlashPlugin(
      {
        name: ext.name,
        cmd: ext.cmd,
        kind: ext.kind || 'snippet',
        presetId: ext.presetId,
        template: ext.template || '',
        autoCopy: ext.autoCopy,
      },
      arg
    )
    return
  }

  const label = `/${ext.cmd}${arg.trim() ? ' ' + arg.trim() : ''}`
  inputText.value = ''
  resizeTextarea()
  if (!window.pywebview?.api?.run_external_plugin) {
    showToast('外部 Python Plugin 需在 Sidecar 環境執行')
    return
  }
  const resp = await window.pywebview.api.run_external_plugin(ext.id, arg)
  if (resp.result) {
    appendLocalToolCard(label, resp.result)
    if (resp.ok && resp.result.primaryCopy) {
      await handleCopy(resp.result.primaryCopy)
      showToast(`已執行「${ext.name}」並複製主要結果`)
    }
  } else if (!resp.ok) {
    showToast(resp.error || '外掛執行失敗')
  }
  focusInput()
}

async function handleReloadPlugins() {
  if (!window.pywebview?.api?.reload_plugins) return
  const list = await window.pywebview.api.reload_plugins()
  if (Array.isArray(list)) {
    externalPlugins.value = list
    showToast(`已重新載入 ${list.length} 個外部外掛`)
  }
}

async function executeSlashPaletteItem(item: SlashPaletteItem) {
  const arg = parsedSlash.value?.arg || ''
  if (item.kind === 'builtin' && item.cmd === 'clear') {
    await handleClear()
    return
  }
  if (item.kind === 'web' && item.shortcut) {
    const url = resolveShortcutUrl(item.shortcut, arg)
    inputText.value = ''
    resizeTextarea()
    await openExternalUrl(url, item.shortcut.name)
    focusInput()
    return
  }
  if (item.kind === 'plugin') {
    if (item.needsArg && !arg.trim()) {
      inputText.value = `/${item.cmd} `
      resizeTextarea()
      focusInput()
      return
    }
    if (item.customPlugin) {
      await runCustomSlashPlugin(item.customPlugin, arg)
      return
    }
    if (item.externalPlugin) {
      await runExternalSlashPlugin(item.externalPlugin, arg)
      return
    }
  }
  if (item.kind === 'tool') {
    if (item.needsArg && !arg.trim()) {
      inputText.value = `/${item.cmd} `
      resizeTextarea()
      focusInput()
      return
    }
    const res = await runLocalSlashCommand(item.cmd, arg)
    if (res) {
      const label = inputText.value.trim() || `/${item.cmd}`
      appendLocalToolCard(label, res)
      if (res.primaryCopy && (item.cmd === 'uuid' || item.cmd === 'calc' || item.cmd === 'pass')) {
        await handleCopy(res.primaryCopy)
        showToast(`已複製：${res.primaryCopy.slice(0, 32)}`)
      }
      inputText.value = ''
      resizeTextarea()
      focusInput()
    }
  }
}

async function tryRunSlashInput(rawInput: string): Promise<boolean> {
  if (!rawInput.startsWith('/')) return false
  const spaceIdx = rawInput.search(/\s/)
  const cmd = (spaceIdx === -1 ? rawInput.slice(1) : rawInput.slice(1, spaceIdx)).toLowerCase()
  const arg = spaceIdx === -1 ? '' : rawInput.slice(spaceIdx + 1)

  if (cmd === 'clear') {
    await handleClear()
    return true
  }

  const exactWeb = (settings.value.webShortcuts || []).find(
    (s) => s.keyword.toLowerCase() === cmd
  )
  if (exactWeb) {
    const url = resolveShortcutUrl(exactWeb, arg)
    inputText.value = ''
    resizeTextarea()
    await openExternalUrl(url, exactWeb.name)
    focusInput()
    return true
  }

  const exactCustom = enabledCustomPlugins.value.find((p) => p.cmd.toLowerCase() === cmd)
  if (exactCustom) {
    await runCustomSlashPlugin(exactCustom, arg)
    return true
  }

  const exactExt = enabledExternalPlugins.value.find((p) => p.cmd.toLowerCase() === cmd)
  if (exactExt) {
    await runExternalSlashPlugin(exactExt, arg)
    return true
  }

  const exactTool = enabledLocalTools.value.find((t) => t.cmd === cmd)
  if (exactTool) {
    const res = await runLocalSlashCommand(cmd, arg)
    if (res) {
      appendLocalToolCard(rawInput, res)
      if (res.primaryCopy && (cmd === 'uuid' || cmd === 'calc' || cmd === 'pass')) {
        await handleCopy(res.primaryCopy)
        showToast(`已複製：${res.primaryCopy.slice(0, 32)}`)
      }
      inputText.value = ''
      resizeTextarea()
      focusInput()
      return true
    }
  }

  if (slashPaletteItems.value.length > 0) {
    const chosen = slashPaletteItems.value[slashActiveIdx.value] || slashPaletteItems.value[0]
    if (chosen) {
      await executeSlashPaletteItem(chosen)
      return true
    }
  }

  return false
}

async function handleSend(
  prefill?: string,
  options?: { displayContent?: string; actionLabel?: string }
) {
  const rawInput = (prefill !== undefined ? prefill : inputText.value).trim()
  const attached = prefill !== undefined ? [] : [...pendingImages.value]

  if (!rawInput && attached.length === 0) return

  if (prefill === undefined && attached.length === 0) {
    if (rawInput.startsWith('/')) {
      const handled = await tryRunSlashInput(rawInput)
      if (handled) return
    }
    if (rawInput.startsWith('=') && rawInput.length > 1) {
      const calcRes = buildCalcResult(rawInput.slice(1))
      if (calcRes && calcRes.primaryCopy) {
        appendLocalToolCard(rawInput, calcRes)
        await handleCopy(calcRes.primaryCopy)
        showToast(`已計算並複製：${calcRes.primaryCopy}`)
        inputText.value = ''
        resizeTextarea()
        focusInput()
        return
      }
    }
  }

  // If user typed a custom instruction while a selection bar is active, combine them cleanly
  let promptToSend = rawInput
  let displayContent = options?.displayContent ?? rawInput
  let actionLabel = options?.actionLabel
  if (prefill === undefined && pendingSelection.value.trim() && rawInput) {
    const sel = pendingSelection.value.trim()
    promptToSend = `${rawInput}\n\n---\n${sel}`
    displayContent = sel
    actionLabel = rawInput
    pendingSelection.value = ''
  }

  const pid = activePreset.value.id
  if (streamingByPreset[pid]) return

  const effectiveText =
    promptToSend ||
    (pid === 'translate' ? '請辨識並翻譯這張圖片中的所有文字。' : '請說明這張圖片的內容。')

  // Save to per-preset prompt history for Up-arrow recall
  if (rawInput && prefill === undefined) {
    if (!historyByPreset[pid]) historyByPreset[pid] = []
    const hist = historyByPreset[pid]
    if (hist[hist.length - 1] !== rawInput) {
      hist.push(rawInput)
      if (hist.length > 30) hist.shift()
    }
    historyCursorByPreset[pid] = hist.length
  }

  if (!messagesByPreset[pid]) messagesByPreset[pid] = []

  const userMsg: ChatMessage = {
    id: `u-${Date.now()}`,
    role: 'user',
    content: displayContent || effectiveText,
    actionLabel,
    images: attached.length ? attached : undefined,
    timestamp: Date.now(),
  }
  const assistantMsgId = `a-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`
  const assistantMsg: ChatMessage = {
    id: assistantMsgId,
    role: 'assistant',
    content: '',
    streaming: true,
    timestamp: Date.now(),
  }

  messagesByPreset[pid].push(userMsg, assistantMsg)
  streamingByPreset[pid] = true
  needsLogin.value = false
  inputText.value = ''
  pendingImages.value = []
  resizeTextarea()
  scrollToBottom(true)

  if (!window.pywebview?.api) {
    assistantMsg.content = '（預覽模式）尚未連接到 Sidecar Python Bridge。'
    assistantMsg.streaming = false
    streamingByPreset[pid] = false
    return
  }

  try {
    const res = await window.pywebview.api.send_message(
      pid,
      assistantMsgId,
      effectiveText,
      activeModelSlug.value,
      attached
    )
    if (!res.ok) {
      assistantMsg.streaming = false
      assistantMsg.error = true
      assistantMsg.content = res.error || '無法送出訊息'
      streamingByPreset[pid] = false
    }
  } catch (err) {
    assistantMsg.streaming = false
    assistantMsg.error = true
    assistantMsg.content = String(err)
    streamingByPreset[pid] = false
  }
}

async function handleStop() {
  const pid = activePreset.value.id
  if (!streamingByPreset[pid]) return
  await window.pywebview?.api.stop_generation(pid)
  const list = messagesByPreset[pid] || []
  const last = list[list.length - 1]
  if (last && last.streaming) {
    last.streaming = false
    if (!last.content) last.content = '（已中止生成）'
  }
  streamingByPreset[pid] = false
}

function getLatestAssistantReply(): { msg: ChatMessage; primaryText: string; lang: string } | null {
  const list = currentMessages.value
  for (let i = list.length - 1; i >= 0; i--) {
    const m = list[i]
    if (m.role === 'assistant' && !m.streaming && !m.error && m.content) {
      const parsed = parseTranslation(m.content)
      if (parsed.structured) {
        if (parsed.main) {
          return { msg: m, primaryText: parsed.main.text, lang: parsed.main.lang }
        }
        if (parsed.items.length > 0) {
          return { msg: m, primaryText: parsed.items[0].text, lang: parsed.items[0].lang }
        }
      }
      return { msg: m, primaryText: m.content, lang: '' }
    }
  }
  return null
}

async function copyLatestReply() {
  const latest = getLatestAssistantReply()
  if (!latest) return
  await handleCopy(latest.primaryText)
  showToast('已複製最新回覆')
  if (settings.value.hideAfterCopy) {
    window.setTimeout(() => handleHide(), 120)
  }
}

function speakLatestReply() {
  const latest = getLatestAssistantReply()
  if (!latest) return
  toggleSpeak(`${latest.msg.id}:shortcut`, latest.primaryText, latest.lang, false)
}

function handleStreamEvent(payload: StreamEventPayload) {
  if (payload.type === 'quota' && payload.quota) {
    quotaGroups.value = payload.quota
    lastQuotaFetchAt = Date.now()
    return
  }
  const pid = payload.presetId
  if (payload.type === 'status') {
    if (payload.statusText === 'warming') warmStateByPreset[pid] = 'warming'
    else if (payload.statusText === 'warm') warmStateByPreset[pid] = 'warm'
    else if (payload.statusText === 'idle') warmStateByPreset[pid] = 'idle'
    return
  }

  const list = messagesByPreset[pid] || []
  const target = payload.messageId
    ? list.find((m) => m.id === payload.messageId)
    : list[list.length - 1]

  if (payload.type === 'delta' && target) {
    target.content += payload.text || ''
    scrollToBottom()
  } else if (payload.type === 'done' && target) {
    if (payload.text && !target.content) {
      target.content = payload.text
    }
    target.streaming = false
    target.durationSeconds = payload.durationSeconds
    target.totalTokens = payload.totalTokens
    streamingByPreset[pid] = false
    warmStateByPreset[pid] = 'warm'
    scrollToBottom()

    if (!isApiFastMode.value && Date.now() - lastQuotaFetchAt > 120000) {
      handleRefreshQuota()
    }

    // Auto-speak word translations only (single words / phrases, never long paragraphs)
    if (pid === 'translate' && settings.value.autoSpeakWord && pid === activePreset.value.id) {
      const parsed = parseTranslation(target.content)
      if (parsed.structured && !parsed.main && parsed.items.length > 0) {
        const first = parsed.items[0]
        toggleSpeak(`${target.id}:item-0:norm`, first.text, first.lang, false)
      }
    }
  } else if (payload.type === 'error' && target) {
    target.streaming = false
    target.error = true
    const errText = payload.error || '發生未知錯誤'
    target.content = errText
    if (/auth|login|credential/i.test(errText)) {
      needsLogin.value = true
    }
    streamingByPreset[pid] = false
    scrollToBottom(true)
  }
}

async function handlePasteBack(text: string) {
  const cleaned = (text || '').trim()
  if (!cleaned) return
  if (window.pywebview?.api?.paste_to_previous) {
    const res = await window.pywebview.api.paste_to_previous(cleaned)
    if (!res.ok) {
      showToast(res.error || '已複製到剪貼簿')
    }
  } else {
    await handleCopy(cleaned)
    showToast('已複製回覆')
  }
}

async function pasteLatestReply() {
  const latest = getLatestAssistantReply()
  if (!latest) return
  await handlePasteBack(latest.primaryText)
}

function runSelectionAction(action: SelectionAction) {
  const selected = pendingSelection.value.trim()
  if (!selected) return
  pendingSelection.value = ''

  const targetPreset = settings.value.presets.find((p) => p.id === action.presetId)
  if (targetPreset) {
    selectPreset(targetPreset.id)
  }

  const promptText = action.prompt.trim()
    ? `${action.prompt.trim()}\n\n---\n${selected}`
    : selected

  nextTick(() => {
    handleSend(promptText, {
      displayContent: selected,
      actionLabel: action.name,
    })
  })
}

function handleHostAction(payload: HostActionPayload) {
  if (payload.hasPrevWindow !== undefined) {
    hasPrevWindow.value = Boolean(payload.hasPrevWindow)
  }
  if (payload.type === 'runSelectionAction') {
    const text = (payload.text || '').trim()
    const actions = settings.value.selectionActions || []
    const act = actions.find((a) => a.id === payload.actionId) || actions[0]
    if (text && act) {
      pendingSelection.value = text
      runSelectionAction(act)
    } else {
      focusInput()
    }
    return
  }
  if (payload.type === 'selectionAction') {
    const text = (payload.text || '').trim()
    if (text) {
      pendingSelection.value = text
      focusInput()
    } else {
      showToast('未偵測到反白文字，可直接輸入提問')
      focusInput()
    }
    return
  }
  if (payload.type === 'translateSelection') {
    const translatePreset = settings.value.presets.find((p) => p.id === 'translate')
    if (translatePreset) {
      selectPreset(translatePreset.id)
    }
    const text = (payload.text || '').trim()
    if (text) {
      nextTick(() => {
        handleSend(text)
      })
    } else {
      focusInput()
    }
  }
}

async function handleSaveSettings(nextSettings: AppSettings) {
  nextSettings.uiZoom = clampZoom(nextSettings.uiZoom)
  nextSettings.scaleWindowWithZoom = Boolean(nextSettings.scaleWindowWithZoom)
  settings.value = nextSettings
  showSettings.value = false
  zoomPreviewDirty.value = false
  applyTheme()
  applyZoom()
  if (window.pywebview?.api) {
    const res = await window.pywebview.api.save_settings(nextSettings)
    hotkeyError.value = res.hotkeyError
    translateHotkeyError.value = res.translateHotkeyError
    settings.value.launchAtLogin = res.launchAtLogin
    showToast(res.hotkeyError || res.translateHotkeyError ? '設定已儲存，部分熱鍵被佔用' : '設定已儲存')
  }
  focusInput()
}

async function handleTogglePin() {
  settings.value.alwaysOnTop = !settings.value.alwaysOnTop
  await window.pywebview?.api.toggle_always_on_top(settings.value.alwaysOnTop)
  showToast(settings.value.alwaysOnTop ? '已釘選置頂' : '已取消置頂（點視窗外自動收起）')
}

async function handleHide() {
  stopSpeaking()
  showModelMenu.value = false
  showSkinMenu.value = false
  await window.pywebview?.api.hide_window()
}

async function handleCopy(text: string) {
  try {
    if (navigator.clipboard?.writeText) {
      await navigator.clipboard.writeText(text)
    } else {
      await window.pywebview?.api.copy_text(text)
    }
  } catch {
    await window.pywebview?.api.copy_text(text)
  }
}

async function handleOpenLogin() {
  await window.pywebview?.api.open_login_terminal()
}

function handleComposerKeydown(e: KeyboardEvent) {
  if (slashPaletteItems.value.length > 0) {
    if (e.key === 'ArrowDown') {
      e.preventDefault()
      slashActiveIdx.value = (slashActiveIdx.value + 1) % slashPaletteItems.value.length
      return
    }
    if (e.key === 'ArrowUp') {
      e.preventDefault()
      slashActiveIdx.value =
        (slashActiveIdx.value - 1 + slashPaletteItems.value.length) %
        slashPaletteItems.value.length
      return
    }
    if (e.key === 'Tab') {
      e.preventDefault()
      const item = slashPaletteItems.value[slashActiveIdx.value] || slashPaletteItems.value[0]
      if (item) {
        inputText.value = item.cmd === 'clear' ? '/clear' : `/${item.cmd} `
        resizeTextarea()
      }
      return
    }
  }

  if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) {
    e.preventDefault()
    handleSend()
    return
  }

  // Up/Down prompt history recall when empty or single-line
  const pid = activePreset.value.id
  const hist = historyByPreset[pid] || []
  if (e.key === 'ArrowUp' && !e.shiftKey && hist.length > 0 && !isMultiline.value) {
    const el = textareaRef.value
    if (!inputText.value || (el && el.selectionStart === 0)) {
      e.preventDefault()
      const cur = historyCursorByPreset[pid] ?? hist.length
      const nextIdx = Math.max(0, cur - 1)
      historyCursorByPreset[pid] = nextIdx
      inputText.value = hist[nextIdx]
      resizeTextarea()
    }
  } else if (e.key === 'ArrowDown' && !e.shiftKey && hist.length > 0 && !isMultiline.value) {
    const cur = historyCursorByPreset[pid] ?? hist.length
    if (cur < hist.length) {
      e.preventDefault()
      const nextIdx = cur + 1
      historyCursorByPreset[pid] = nextIdx
      inputText.value = nextIdx < hist.length ? hist[nextIdx] : ''
      resizeTextarea()
    }
  }
}

function handleGlobalKeydown(e: KeyboardEvent) {
  if (e.key === 'Escape') {
    if (previewImageSrc.value) {
      closeImagePreview()
    } else if (showModelMenu.value || showSkinMenu.value) {
      showModelMenu.value = false
      showSkinMenu.value = false
      focusInput()
    } else if (showSettings.value) {
      handleCloseSettings()
    } else if (pendingSelection.value) {
      pendingSelection.value = ''
      focusInput()
    } else {
      handleHide()
    }
    return
  }

  // Number keys 1-9 execute Selection Action immediately when composer is empty
  if (
    pendingSelection.value &&
    !showSettings.value &&
    !inputText.value &&
    !e.ctrlKey &&
    !e.altKey &&
    !e.metaKey &&
    !e.isComposing &&
    /^[1-9]$/.test(e.key)
  ) {
    const idx = parseInt(e.key, 10) - 1
    const actions = settings.value.selectionActions || []
    if (idx >= 0 && idx < actions.length) {
      e.preventDefault()
      runSelectionAction(actions[idx])
      return
    }
  }

  // Ctrl + Shift + C -> Copy latest reply/translation
  if (e.ctrlKey && e.shiftKey && !e.altKey && e.key.toLowerCase() === 'c') {
    e.preventDefault()
    copyLatestReply()
    return
  }

  // Ctrl + Shift + V -> Paste latest reply back to previous window
  if (e.ctrlKey && e.shiftKey && !e.altKey && e.key.toLowerCase() === 'v') {
    e.preventDefault()
    pasteLatestReply()
    return
  }

  // Ctrl + Shift + R -> Speak latest reply/translation
  if (e.ctrlKey && e.shiftKey && !e.altKey && e.key.toLowerCase() === 'r') {
    e.preventDefault()
    speakLatestReply()
    return
  }

  // Ctrl + (+) / (=) / (-) / (0) -> UI Zoom controls
  if (e.ctrlKey && !e.altKey) {
    if (e.key === '+' || e.key === '=' || e.code === 'Equal' || e.code === 'NumpadAdd') {
      e.preventDefault()
      if (!showSettings.value) adjustZoom(10)
      return
    }
    if (e.key === '-' || e.key === '_' || e.code === 'Minus' || e.code === 'NumpadSubtract') {
      e.preventDefault()
      if (!showSettings.value) adjustZoom(-10)
      return
    }
    if (!e.shiftKey && (e.key === '0' || e.code === 'Digit0' || e.code === 'Numpad0')) {
      e.preventDefault()
      if (!showSettings.value) resetZoom()
      return
    }
  }

  if (e.ctrlKey && !e.altKey && !e.shiftKey) {
    const num = parseInt(e.key, 10)
    if (num >= 1 && num <= settings.value.presets.length) {
      e.preventDefault()
      selectPreset(settings.value.presets[num - 1].id)
      return
    }
    if (e.key.toLowerCase() === 'l') {
      e.preventDefault()
      handleClear()
    }
  }
}

function handleGlobalWheel(e: WheelEvent) {
  if (!e.ctrlKey) return
  e.preventDefault()
  if (showSettings.value) return
  if (e.deltaY < 0) {
    adjustZoom(5)
  } else if (e.deltaY > 0) {
    adjustZoom(-5)
  }
}

function handleWindowClick() {
  if (showModelMenu.value) showModelMenu.value = false
  if (showSkinMenu.value) showSkinMenu.value = false
}

async function initBridge() {
  if (!window.pywebview?.api) return
  try {
    const state = await window.pywebview.api.get_initial_state()
    if (state.settings) {
      state.settings.uiZoom = clampZoom(state.settings.uiZoom ?? 100)
      state.settings.scaleWindowWithZoom = state.settings.scaleWindowWithZoom ?? true
      state.settings.selectionActionMode = state.settings.selectionActionMode || 'tooltip'
      if (!Array.isArray(state.settings.webShortcuts)) {
        state.settings.webShortcuts = JSON.parse(JSON.stringify(DEFAULT_WEB_SHORTCUTS))
      }
      if (!Array.isArray(state.settings.selectionActions) || state.settings.selectionActions.length === 0) {
        state.settings.selectionActions = JSON.parse(JSON.stringify(DEFAULT_SELECTION_ACTIONS))
      }
      if (!Array.isArray(state.settings.disabledLocalTools)) {
        state.settings.disabledLocalTools = []
      }
      if (!Array.isArray(state.settings.customPlugins)) {
        state.settings.customPlugins = []
      }
      settings.value = state.settings
    }
    if (Array.isArray(state.externalPlugins)) {
      externalPlugins.value = state.externalPlugins
    }
    if (state.pluginsDir) {
      pluginsDir.value = state.pluginsDir
    }
    if (state.models && state.models.length > 0) {
      models.value = state.models
    }
    if (state.quota && state.quota.length > 0) {
      quotaGroups.value = state.quota
      lastQuotaFetchAt = Date.now()
    }
    hotkeyError.value = state.hotkeyError
    translateHotkeyError.value = state.translateHotkeyError
    applyTheme()
    applyZoom()
    resizeTextarea()
    focusInput()
  } catch {
    // fallback
  }
}

onMounted(() => {
  window.__quickChatEvent = handleStreamEvent
  window.__quickChatAction = handleHostAction
  window.__quickChatFocus = () => focusInput()
  window.addEventListener('keydown', handleGlobalKeydown)
  window.addEventListener('wheel', handleGlobalWheel, { passive: false })
  window.addEventListener('click', handleWindowClick)
  window.addEventListener('pywebviewready', initBridge)
  if (window.pywebview?.api) {
    initBridge()
  }
  applyZoom()
  resizeTextarea()
  focusInput()
})

onUnmounted(() => {
  if (zoomPersistTimer !== null) {
    window.clearTimeout(zoomPersistTimer)
    zoomPersistTimer = null
  }
  window.removeEventListener('keydown', handleGlobalKeydown)
  window.removeEventListener('wheel', handleGlobalWheel)
  window.removeEventListener('click', handleWindowClick)
  window.removeEventListener('pywebviewready', initBridge)
})
</script>

<template>
  <div
    class="shell"
    :class="{ dragging: isDraggingFile }"
    @dragover.prevent="handleDragOver"
    @dragleave.self="isDraggingFile = false"
    @drop.prevent="handleDrop"
  >
    <!-- Skin Ambient Glow -->
    <div class="ambient-glow" />

    <!-- Top Header (Draggable) -->
    <header class="topbar pywebview-drag-region">
      <div class="preset-strip">
        <button
          v-for="(preset, index) in settings.presets"
          :key="preset.id"
          type="button"
          class="preset-tab"
          :class="{ active: preset.id === activePreset.id }"
          :title="`${preset.name} (Ctrl+${index + 1})`"
          @click="selectPreset(preset.id)"
        >
          <span
            class="tab-icon"
            :style="{
              color: preset.id === activePreset.id ? 'var(--skin-accent)' : 'var(--text-muted)',
              background: preset.id === activePreset.id ? 'var(--skin-accent-soft)' : 'transparent',
            }"
          >
            <PresetIcon :name="preset.icon" :size="12" :stroke-width="2" />
          </span>
          <span class="tab-label">{{ preset.name }}</span>
          <span v-if="streamingByPreset[preset.id]" class="tab-busy" />
        </button>

        <button type="button" class="icon-btn add-btn" title="新增或管理主題" @click="showSettings = true">
          <Plus :size="13" />
        </button>
      </div>

      <div class="topbar-actions">
        <!-- Custom Model Picker + Live Quota -->
        <div class="popover-anchor" @click.stop>
          <button
            type="button"
            class="model-trigger"
            :class="{ open: showModelMenu }"
            @click="showModelMenu = !showModelMenu; showSkinMenu = false"
          >
            <Zap v-if="isApiFastMode" :size="11" class="fast-bolt" />
            <span
              v-else
              class="model-dot"
              :style="{ background: quotaTone(activeQuotaPercent) }"
            />
            <span class="model-name">{{ activeModelLabel }}</span>
            <span
              v-if="!isApiFastMode && activeQuotaPercent !== null"
              class="quota-chip"
              :style="{ color: quotaTone(activeQuotaPercent) }"
            >
              {{ activeQuotaPercent }}%
            </span>
            <ChevronDown :size="12" class="chev" />
          </button>

          <transition name="pop">
            <div v-if="showModelMenu" class="glass-menu model-menu">
              <!-- Live Quota Panel -->
              <div v-if="!isApiFastMode" class="quota-panel">
                <div class="quota-head">
                  <span class="quota-title">{{ activeQuotaGroup?.name || '模型額度' }}</span>
                  <button
                    type="button"
                    class="quota-refresh"
                    :disabled="refreshingQuota"
                    title="重新整理額度"
                    @click.stop="handleRefreshQuota"
                  >
                    <RefreshCw :size="11" :class="{ spin: refreshingQuota }" />
                  </button>
                </div>

                <div v-if="activeQuotaGroup" class="quota-bars">
                  <div
                    v-for="b in activeQuotaGroup.buckets"
                    :key="b.id"
                    class="quota-row"
                  >
                    <div class="quota-row-top">
                      <span>{{ b.window === '5h' ? '5 小時額度' : '每週額度' }}</span>
                      <span class="quota-val" :style="{ color: quotaTone(b.percent) }">
                        {{ b.percent ?? '--' }}%
                        <small v-if="b.resetTime">{{ formatResetTime(b.resetTime) }}</small>
                      </span>
                    </div>
                    <div class="quota-track">
                      <div
                        class="quota-fill"
                        :style="{
                          width: `${b.percent ?? 0}%`,
                          background: quotaTone(b.percent),
                        }"
                      />
                    </div>
                  </div>
                </div>
                <div v-else class="quota-loading">讀取額度中…</div>
              </div>

              <div class="menu-title">
                {{ isApiFastMode ? '已啟用 Gemini API 極速模式' : '選擇模型（Antigravity 額度）' }}
              </div>
              <button
                v-for="m in models"
                :key="m.slug"
                type="button"
                class="menu-item"
                :class="{ selected: m.slug === activeModelSlug && !isApiFastMode }"
                @click="selectModel(m.slug)"
              >
                <span>{{ m.label }}</span>
                <Check v-if="m.slug === activeModelSlug && !isApiFastMode" :size="13" class="menu-check" />
              </button>
            </div>
          </transition>
        </div>

        <div class="divider-v" />

        <!-- Compact UI Zoom Control -->
        <div class="zoom-control" @click.stop>
          <button
            type="button"
            class="zoom-btn"
            :disabled="settings.uiZoom <= MIN_ZOOM"
            title="縮小介面 (Ctrl + -)"
            @click="adjustZoom(-10)"
          >
            <Minus :size="11" />
          </button>
          <button
            type="button"
            class="zoom-readout"
            :class="{ modified: settings.uiZoom !== 100 }"
            title="重設縮放為 100% (Ctrl + 0)"
            @click="resetZoom"
          >
            {{ settings.uiZoom }}%
          </button>
          <button
            type="button"
            class="zoom-btn"
            :disabled="settings.uiZoom >= MAX_ZOOM"
            title="放大介面 (Ctrl + +)"
            @click="adjustZoom(10)"
          >
            <Plus :size="11" />
          </button>
        </div>

        <div class="divider-v" />

        <!-- One-Click Theme Skin Switcher (Grouped Dark / Light) -->
        <div class="popover-anchor" @click.stop>
          <button
            type="button"
            class="icon-btn"
            :class="{ pinned: showSkinMenu }"
            :title="`切換風格主題（目前：${activeSkin.name}）`"
            @click="showSkinMenu = !showSkinMenu; showModelMenu = false"
          >
            <Palette :size="14" />
          </button>

          <transition name="pop">
            <div v-if="showSkinMenu" class="glass-menu skin-menu">
              <div class="menu-group-label"><Moon :size="11" /><span>暗色系</span></div>
              <button
                v-for="skin in darkSkins"
                :key="skin.id"
                type="button"
                class="menu-item skin-row"
                :class="{ selected: settings.theme === skin.id }"
                @click="selectSkin(skin.id)"
              >
                <span class="skin-row-left">
                  <span class="skin-swatch" :style="{ background: skin.previewBg, borderColor: skin.previewAccent }">
                    <span class="skin-swatch-dot" :style="{ background: skin.previewAccent }" />
                  </span>
                  <span class="skin-row-text">
                    <span class="skin-row-name">{{ skin.name }}</span>
                    <span class="skin-row-sub">{{ skin.subtitle }}</span>
                  </span>
                </span>
                <Check v-if="settings.theme === skin.id" :size="13" class="menu-check" />
              </button>

              <div class="menu-group-sep" />

              <div class="menu-group-label"><Sun :size="11" /><span>亮色系</span></div>
              <button
                v-for="skin in lightSkins"
                :key="skin.id"
                type="button"
                class="menu-item skin-row"
                :class="{ selected: settings.theme === skin.id }"
                @click="selectSkin(skin.id)"
              >
                <span class="skin-row-left">
                  <span class="skin-swatch" :style="{ background: skin.previewBg, borderColor: skin.previewAccent }">
                    <span class="skin-swatch-dot" :style="{ background: skin.previewAccent }" />
                  </span>
                  <span class="skin-row-text">
                    <span class="skin-row-name">{{ skin.name }}</span>
                    <span class="skin-row-sub">{{ skin.subtitle }}</span>
                  </span>
                </span>
                <Check v-if="settings.theme === skin.id" :size="13" class="menu-check" />
              </button>
            </div>
          </transition>
        </div>

        <button type="button" class="icon-btn" title="清空對話 (/clear)" @click="handleClear">
          <Eraser :size="14" />
        </button>

        <button
          type="button"
          class="icon-btn"
          :class="{ pinned: settings.alwaysOnTop }"
          :title="settings.alwaysOnTop ? '已釘選置頂（點此取消並啟用失焦收起）' : '點此釘選視窗在最上層'"
          @click="handleTogglePin"
        >
          <Pin v-if="settings.alwaysOnTop" :size="14" />
          <PinOff v-else :size="14" />
        </button>

        <button type="button" class="icon-btn" title="設定" @click="showSettings = true">
          <Settings :size="14" />
        </button>

        <button type="button" class="icon-btn" title="隱藏 (Esc)" @click="handleHide">
          <Minus :size="14" />
        </button>
      </div>
    </header>

    <!-- Banners -->
    <div v-if="hotkeyError || translateHotkeyError" class="banner">
      <span>{{ hotkeyError || translateHotkeyError }}</span>
      <button type="button" @click="showSettings = true">更改熱鍵</button>
    </div>

    <div v-if="needsLogin" class="banner">
      <span>偵測到 agy CLI 尚未登入 Google 帳號</span>
      <button type="button" @click="handleOpenLogin">
        <Terminal :size="12" />
        開啟終端機登入
      </button>
    </div>

    <!-- Selection Multi-Action Bar -->
    <SelectionActionBar
      v-if="pendingSelection"
      :text="pendingSelection"
      :actions="settings.selectionActions"
      @run="runSelectionAction"
      @dismiss="pendingSelection = ''; focusInput()"
    />

    <!-- Chat Area -->
    <main ref="chatScrollRef" class="chat-canvas">
      <div v-if="currentMessages.length === 0" class="empty-state">
        <div class="hero-row">
          <div class="hero-squircle">
            <PresetIcon :name="activePreset.icon" :size="19" :stroke-width="1.9" />
          </div>
          <div class="hero-copy">
            <h1>{{ activePreset.name }}</h1>
            <p>{{ activePreset.description || '快速獨立提問，不建立額外 Antigravity 對話' }}</p>
          </div>
        </div>

        <div v-if="activePreset.starters && activePreset.starters.length" class="command-section">
          <div class="section-label">快速開始</div>
          <div class="command-list">
            <button
              v-for="s in activePreset.starters"
              :key="s"
              type="button"
              class="command-row"
              @click="handleSend(s)"
            >
              <span class="cmd-left">
                <span class="cmd-icon">
                  <PresetIcon :name="activePreset.icon" :size="12" />
                </span>
                <span class="cmd-text">{{ s }}</span>
              </span>
              <span class="cmd-return">
                <CornerDownLeft :size="11" />
              </span>
            </button>
          </div>
        </div>
      </div>

      <div v-else class="messages-list">
        <MessageBubble
          v-for="msg in currentMessages"
          :key="msg.id"
          :message="msg"
          :preset-id="activePreset.id"
          :preset-name="activePreset.name"
          :preset-icon="activePreset.icon"
          :preset-accent="activeSkin.previewAccent"
          :can-paste-back="hasPrevWindow"
          @copy="handleCopy"
          @paste-back="handlePasteBack"
          @preview-image="openImagePreview"
        />
      </div>
    </main>

    <!-- Toast -->
    <transition name="fade">
      <div v-if="toastText" class="toast">{{ toastText }}</div>
    </transition>

    <!-- Image Lightbox -->
    <transition name="fade">
      <div v-if="previewImageSrc" class="image-lightbox" title="點擊或按 Esc 關閉" @click="closeImagePreview">
        <img :src="previewImageSrc" alt="圖片預覽" @click.stop />
        <button type="button" class="lightbox-close" title="關閉 (Esc)" @click.stop="closeImagePreview">
          <X :size="16" />
        </button>
      </div>
    </transition>

    <!-- Composer -->
    <section class="composer-area">
      <!-- Unified Slash Command Palette (/web shortcuts, /local tools, /clear) -->
      <div v-if="slashPaletteItems.length > 0" ref="slashPaletteRef" class="slash-palette">
        <button
          v-for="(item, idx) in slashPaletteItems"
          :key="item.id"
          type="button"
          class="slash-row"
          :class="{ active: idx === slashActiveIdx }"
          @mousemove="handleSlashMouseMove(idx, $event)"
          @mousedown.prevent="executeSlashPaletteItem(item)"
        >
          <div class="slash-left">
            <span class="slash-icon" :class="item.kind">
              <Globe v-if="item.kind === 'web'" :size="13" />
              <Puzzle v-else-if="item.kind === 'plugin'" :size="13" />
              <Wrench v-else-if="item.kind === 'tool'" :size="13" />
              <Eraser v-else :size="13" />
            </span>
            <code class="slash-cmd">/{{ item.cmd }}</code>
            <span v-if="item.title" class="slash-title">{{ item.title }}</span>
            <span class="slash-desc">{{ item.subtitle }}</span>
          </div>
          <span class="kbd">{{ idx === slashActiveIdx ? '↵' : 'Tab' }}</span>
        </button>
      </div>

      <!-- Instant Auto-Detected Local Tool / Web Pattern Strip -->
      <div v-else-if="instantSuggestions.length > 0" class="instant-strip">
        <div v-for="s in instantSuggestions" :key="s.id" class="instant-card">
          <div class="instant-left">
            <span class="instant-badge" :class="s.kind">{{ s.badge }}</span>
            <span v-if="s.swatch" class="instant-swatch" :style="{ background: s.swatch }" />
            <div class="instant-text">
              <span class="instant-title">{{ s.title }}</span>
              <span class="instant-sub">{{ s.preview }}</span>
            </div>
          </div>
          <div class="instant-actions">
            <button
              v-if="s.url"
              type="button"
              class="inst-btn primary"
              @click="handleInstantOpen(s)"
            >
              <ExternalLink :size="11" />
              <span>開啟</span>
            </button>
            <button
              v-if="s.copyValue"
              type="button"
              class="inst-btn primary"
              @click="handleInstantCopy(s)"
            >
              <Copy :size="11" />
              <span>複製</span>
            </button>
            <button
              v-if="s.toolResult"
              type="button"
              class="inst-btn"
              @click="handleInstantExpand(s)"
            >
              <span>展開</span>
            </button>
          </div>
        </div>
      </div>

      <!-- Pending Image Thumbnails -->
      <div v-if="pendingImages.length" class="attach-strip">
        <div v-for="img in pendingImages" :key="img.id" class="attach-item">
          <img :src="img.dataUrl" :alt="img.name" title="點擊放大" @click="openImagePreview(img.dataUrl)" />
          <button type="button" class="attach-remove" title="移除圖片" @click="removePendingImage(img.id)">
            <X :size="10" />
          </button>
        </div>
      </div>

      <div class="composer-box" :class="{ multiline: isMultiline }">
        <input
          ref="fileInputRef"
          type="file"
          accept="image/*"
          multiple
          hidden
          @change="handleFileInputChange"
        />
        <button
          type="button"
          class="attach-btn"
          title="附加或直接 Ctrl+V 貼上截圖"
          @click="openFilePicker"
        >
          <ImagePlus :size="15" />
        </button>

        <textarea
          ref="textareaRef"
          v-model="inputText"
          rows="1"
          :placeholder="
            pendingSelection
              ? '按 1–7 執行上方動作，或直接輸入自訂指令 + Enter…'
              : `在「${activePreset.name}」提問，輸入 / 開啟快捷網址與擴充工具，或貼上截圖 / JWT / JSON…`
          "
          @input="resizeTextarea"
          @keydown="handleComposerKeydown"
          @paste="handlePaste"
        />

        <button
          v-if="isStreaming"
          type="button"
          class="submit-btn stop"
          title="停止生成"
          @click="handleStop"
        >
          <span class="stop-ring" />
          <span class="stop-glyph" />
        </button>
        <button
          v-else
          type="button"
          class="submit-btn"
          :disabled="!canSend"
          title="送出 (Enter)"
          @click="handleSend()"
        >
          <ArrowUp :size="15" :stroke-width="2.3" />
        </button>
      </div>
    </section>

    <!-- Bottom Action Bar -->
    <footer class="action-bar">
      <div class="bar-left">
        <span
          class="status-dot"
          :class="{ busy: isStreaming || warmStateByPreset[activePreset.id] === 'warming' }"
        />
        <span class="bar-label">{{ statusLabel }}</span>
        <span class="hotkey-readout">
          <span v-for="part in hotkeyParts" :key="part" class="kbd">{{ part }}</span>
        </span>
      </div>

      <div class="bar-right">
        <span class="action-hint hint-copy" title="複製最新回覆 (Ctrl + Shift + C)">
          <span>複製</span>
          <span class="kbd">Ctrl</span>
          <span class="kbd">Shift</span>
          <span class="kbd">C</span>
        </span>
        <span class="bar-sep sep-copy" />
        <span class="action-hint hint-speak" title="朗讀最新回覆 (Ctrl + Shift + R)">
          <span>朗讀</span>
          <span class="kbd">Ctrl</span>
          <span class="kbd">Shift</span>
          <span class="kbd">R</span>
        </span>
        <span class="bar-sep sep-speak" />
        <span class="action-hint hint-clear" title="清空目前對話 (Ctrl + L)">
          <span>清空</span>
          <span class="kbd">Ctrl</span>
          <span class="kbd">L</span>
        </span>
        <span class="bar-sep sep-clear" />
        <span class="action-hint hint-hide">
          <span>隱藏</span>
          <span class="kbd">Esc</span>
        </span>
      </div>
    </footer>

    <SettingsModal
      v-if="showSettings"
      :settings="settings"
      :models="models"
      :external-plugins="externalPlugins"
      :plugins-dir="pluginsDir"
      :hotkey-error="hotkeyError"
      :translate-hotkey-error="translateHotkeyError"
      @close="handleCloseSettings"
      @save="handleSaveSettings"
      @preview-theme="handlePreviewTheme"
      @preview-zoom="handlePreviewZoom"
      @reload-plugins="handleReloadPlugins"
    />
  </div>
</template>

<style scoped>
.shell {
  display: flex;
  flex-direction: column;
  width: 100%;
  height: 100%;
  background: var(--bg-root);
  position: relative;
  overflow: hidden;
  transition: background 0.22s ease;
}

.shell.dragging::after {
  content: '放開以附加圖片提問';
  position: absolute;
  inset: 10px;
  border-radius: 12px;
  border: 2px dashed var(--skin-accent);
  background: rgba(10, 12, 18, 0.72);
  backdrop-filter: blur(4px);
  color: var(--text-primary);
  font-size: 15px;
  font-weight: 600;
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 80;
  pointer-events: none;
}

.ambient-glow {
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  height: 130px;
  background: var(--skin-glow);
  pointer-events: none;
  z-index: 0;
  transition: background 0.3s ease;
}

.topbar {
  position: relative;
  z-index: 15;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  height: 46px;
  padding: 0 11px;
  border-bottom: 1px solid var(--border-subtle);
  user-select: none;
  flex-shrink: 0;
}

.preset-strip {
  display: flex;
  align-items: center;
  gap: 3px;
  overflow-x: auto;
  scrollbar-width: none;
  min-width: 0;
}

.preset-strip::-webkit-scrollbar {
  display: none;
}

.preset-tab {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 29px;
  padding: 0 10px 0 6px;
  border-radius: 8px;
  border: 1px solid transparent;
  background: transparent;
  color: var(--text-secondary);
  font-size: 12.5px;
  font-weight: 500;
  cursor: pointer;
  white-space: nowrap;
  flex-shrink: 0;
  transition: all 0.14s ease;
}

.preset-tab:hover {
  background: var(--bg-hover);
  color: var(--text-primary);
}

.preset-tab.active {
  background: var(--bg-active);
  border-color: var(--border-subtle);
  box-shadow: var(--specular);
  color: var(--text-primary);
  font-weight: 600;
}

.tab-icon {
  width: 19px;
  height: 19px;
  border-radius: 5px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  transition: all 0.14s ease;
}

.tab-busy {
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: var(--skin-accent);
  animation: pulseBusy 1s infinite;
}

@keyframes pulseBusy {
  0%, 100% { opacity: 0.3; }
  50% { opacity: 1; }
}

.topbar-actions {
  display: flex;
  align-items: center;
  gap: 3px;
  flex-shrink: 0;
}

.popover-anchor {
  position: relative;
}

.model-trigger {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 27px;
  padding: 0 9px;
  border-radius: 7px;
  border: 1px solid var(--border-subtle);
  background: var(--bg-surface);
  box-shadow: var(--specular);
  color: var(--text-secondary);
  font-size: 11.5px;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.14s ease;
}

.model-trigger:hover,
.model-trigger.open {
  border-color: var(--border-strong);
  color: var(--text-primary);
}

.model-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--skin-accent);
}

.fast-bolt {
  color: var(--skin-accent);
}

.model-name {
  max-width: 118px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.quota-chip {
  font-family: var(--font-mono);
  font-size: 10.5px;
  font-weight: 600;
  padding-left: 2px;
}

.chev {
  opacity: 0.6;
}

.glass-menu {
  position: absolute;
  top: calc(100% + 6px);
  right: 0;
  padding: 5px;
  border-radius: 11px;
  background: var(--bg-popover);
  box-shadow: var(--shadow-popover);
  z-index: 50;
}

.model-menu {
  width: 268px;
  max-height: 390px;
  overflow-y: auto;
}

.skin-menu {
  width: 234px;
  max-height: 410px;
  overflow-y: auto;
}

.quota-panel {
  padding: 8px 9px;
  margin-bottom: 5px;
  border-radius: 8px;
  background: var(--bg-elevated);
  border: 1px solid var(--border-subtle);
}

.quota-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 6px;
}

.quota-title {
  font-size: 11px;
  font-weight: 600;
  color: var(--text-primary);
}

.quota-refresh {
  width: 22px;
  height: 22px;
  border-radius: 5px;
  border: none;
  background: transparent;
  color: var(--text-muted);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
}

.quota-refresh:hover {
  background: var(--bg-hover);
  color: var(--text-primary);
}

.quota-bars {
  display: flex;
  flex-direction: column;
  gap: 7px;
}

.quota-row {
  display: flex;
  flex-direction: column;
  gap: 3px;
}

.quota-row-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 11px;
  color: var(--text-secondary);
}

.quota-val {
  font-family: var(--font-mono);
  font-weight: 600;
  font-size: 11px;
}

.quota-val small {
  font-family: var(--font-sans);
  font-weight: 400;
  font-size: 10px;
  color: var(--text-muted);
  margin-left: 4px;
}

.quota-track {
  width: 100%;
  height: 4px;
  border-radius: 999px;
  background: var(--bg-root);
  overflow: hidden;
}

.quota-fill {
  height: 100%;
  border-radius: 999px;
  transition: width 0.3s ease;
}

.quota-loading {
  font-size: 11px;
  color: var(--text-muted);
}

.menu-group-label {
  display: flex;
  align-items: center;
  gap: 5px;
  font-size: 10.5px;
  font-weight: 600;
  color: var(--text-muted);
  padding: 4px 8px 4px;
}

.menu-group-sep {
  height: 1px;
  background: var(--border-subtle);
  margin: 5px 4px;
}

.spin {
  animation: spinRing 0.8s linear infinite;
}

.menu-title {
  font-size: 10.5px;
  font-weight: 600;
  color: var(--text-muted);
  padding: 4px 8px 6px;
  letter-spacing: 0.03em;
}

.menu-item {
  width: 100%;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 6px 8px;
  border-radius: 7px;
  border: none;
  background: transparent;
  color: var(--text-secondary);
  font-size: 12px;
  text-align: left;
  cursor: pointer;
}

.menu-item:hover {
  background: var(--bg-hover);
  color: var(--text-primary);
}

.menu-item.selected {
  background: var(--bg-active);
  color: var(--text-primary);
  font-weight: 600;
}

.menu-check {
  color: var(--skin-accent);
  flex-shrink: 0;
}

.skin-row {
  padding: 7px 8px;
}

.skin-row-left {
  display: flex;
  align-items: center;
  gap: 9px;
}

.skin-swatch {
  width: 22px;
  height: 22px;
  border-radius: 6px;
  border: 1.5px solid;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.skin-swatch-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
}

.skin-row-text {
  display: flex;
  flex-direction: column;
  line-height: 1.25;
}

.skin-row-name {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--text-primary);
}

.skin-row-sub {
  font-size: 10.5px;
  color: var(--text-muted);
}

.pop-enter-active,
.pop-leave-active {
  transition: opacity 0.12s ease, transform 0.12s ease;
}
.pop-enter-from,
.pop-leave-to {
  opacity: 0;
  transform: translateY(-4px) scale(0.98);
}

.divider-v {
  width: 1px;
  height: 15px;
  background: var(--border-subtle);
  margin: 0 2px;
  flex-shrink: 0;
}

.zoom-control {
  display: inline-flex;
  align-items: center;
  height: 27px;
  border-radius: 7px;
  border: 1px solid var(--border-subtle);
  background: var(--bg-surface);
  box-shadow: var(--specular);
  overflow: hidden;
  flex-shrink: 0;
}

.zoom-btn {
  width: 20px;
  height: 100%;
  border: none;
  background: transparent;
  color: var(--text-muted);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  transition: background 0.13s ease, color 0.13s ease;
}

.zoom-btn:hover:not(:disabled) {
  background: var(--bg-hover);
  color: var(--text-primary);
}

.zoom-btn:disabled {
  opacity: 0.35;
  cursor: not-allowed;
}

.zoom-readout {
  min-width: 34px;
  height: 100%;
  padding: 0 3px;
  border: none;
  border-left: 1px solid var(--border-subtle);
  border-right: 1px solid var(--border-subtle);
  background: transparent;
  color: var(--text-secondary);
  font-family: var(--font-mono);
  font-size: 10.5px;
  font-weight: 600;
  line-height: 1;
  cursor: pointer;
  transition: background 0.13s ease, color 0.13s ease;
}

.zoom-readout:hover {
  background: var(--bg-hover);
  color: var(--text-primary);
}

.zoom-readout.modified {
  color: var(--skin-accent);
  background: var(--skin-accent-soft);
}

.icon-btn {
  width: 27px;
  height: 27px;
  border-radius: 7px;
  border: 1px solid transparent;
  background: transparent;
  color: var(--text-muted);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  transition: all 0.13s ease;
}

.icon-btn:hover {
  background: var(--bg-hover);
  color: var(--text-primary);
}

.icon-btn.pinned {
  color: var(--skin-accent);
  background: var(--skin-accent-soft);
}

.add-btn {
  width: 24px;
  height: 24px;
  margin-left: 2px;
  flex-shrink: 0;
}

.banner {
  position: relative;
  z-index: 5;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 6px 14px;
  font-size: 12px;
  background: rgba(245, 166, 35, 0.11);
  border-bottom: 1px solid rgba(245, 166, 35, 0.25);
  color: #f5b942;
}

.banner button {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 2px 9px;
  border-radius: 6px;
  border: 1px solid rgba(245, 166, 35, 0.4);
  background: rgba(245, 166, 35, 0.14);
  color: inherit;
  font-size: 11.5px;
  cursor: pointer;
}

.chat-canvas {
  position: relative;
  z-index: 1;
  flex: 1;
  overflow-y: auto;
  padding: 16px 14px 8px;
  min-height: 0;
}

.empty-state {
  width: 100%;
  max-width: 100%;
  margin: 16px 0 0;
}

.hero-row {
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 14px 16px;
  border-radius: 12px;
  background: var(--bg-surface);
  border: 1px solid var(--border-subtle);
  box-shadow: var(--specular);
  margin-bottom: 18px;
}

.hero-squircle {
  width: 40px;
  height: 40px;
  border-radius: 11px;
  border: 1px solid var(--border-subtle);
  background: var(--skin-accent-soft);
  color: var(--skin-accent);
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.hero-copy h1 {
  font-family: var(--font-display);
  font-size: 16px;
  font-weight: 600;
  letter-spacing: -0.01em;
  line-height: 1.3;
}

.hero-copy p {
  font-size: 12.5px;
  color: var(--text-secondary);
  margin-top: 2px;
}

.command-section {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.section-label {
  font-size: 11px;
  font-weight: 600;
  color: var(--text-muted);
  padding: 0 6px;
  letter-spacing: 0.03em;
}

.command-list {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.command-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  width: 100%;
  padding: 9px 10px;
  border-radius: 9px;
  border: 1px solid transparent;
  background: transparent;
  color: var(--text-secondary);
  text-align: left;
  font-size: 13px;
  cursor: pointer;
  transition: all 0.12s ease;
}

.command-row:hover {
  background: var(--bg-hover);
  border-color: var(--border-subtle);
  color: var(--text-primary);
}

.cmd-left {
  display: flex;
  align-items: center;
  gap: 10px;
  min-width: 0;
}

.cmd-icon {
  width: 22px;
  height: 22px;
  border-radius: 6px;
  background: var(--skin-accent-soft);
  color: var(--skin-accent);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.cmd-text {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.cmd-return {
  width: 20px;
  height: 20px;
  border-radius: 5px;
  background: var(--bg-kbd);
  border: 1px solid var(--border-subtle);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  color: var(--text-muted);
  opacity: 0;
  transition: opacity 0.12s ease;
  flex-shrink: 0;
}

.command-row:hover .cmd-return {
  opacity: 1;
}

.messages-list {
  display: flex;
  flex-direction: column;
  width: 100%;
  max-width: 100%;
  margin: 0;
}

.toast {
  position: absolute;
  bottom: 96px;
  left: 50%;
  transform: translateX(-50%);
  background: var(--bg-popover);
  border: 1px solid var(--border-strong);
  color: var(--text-primary);
  padding: 5px 13px;
  border-radius: 999px;
  font-size: 11.5px;
  box-shadow: var(--shadow-popover);
  z-index: 30;
}

.fade-enter-active,
.fade-leave-active {
  transition: opacity 0.18s ease;
}
.fade-enter-from,
.fade-leave-to {
  opacity: 0;
}

.composer-area {
  position: relative;
  z-index: 5;
  padding: 8px 14px 10px;
  flex-shrink: 0;
}

.slash-palette {
  position: absolute;
  bottom: calc(100% + 2px);
  left: 14px;
  right: 14px;
  max-height: 270px;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 2px;
  padding: 5px;
  border-radius: 10px;
  background: var(--bg-popover);
  border: 1px solid var(--border-subtle);
  box-shadow: var(--shadow-popover);
  z-index: 25;
}

.slash-row {
  width: 100%;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 6px 9px;
  border-radius: 7px;
  border: none;
  background: transparent;
  color: var(--text-primary);
  text-align: left;
  cursor: pointer;
  transition: background 0.12s ease;
}

.slash-row:hover,
.slash-row.active {
  background: var(--bg-active);
}

.slash-left {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 12px;
  min-width: 0;
  overflow: hidden;
}

.slash-icon {
  width: 22px;
  height: 22px;
  border-radius: 6px;
  background: var(--skin-accent-soft);
  color: var(--skin-accent);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.slash-icon.tool {
  background: rgba(52, 211, 153, 0.14);
  color: var(--success);
}

.slash-icon.plugin {
  background: rgba(167, 139, 250, 0.16);
  color: #a78bfa;
}

.slash-cmd {
  font-family: var(--font-mono);
  font-weight: 600;
  color: var(--skin-accent);
  flex-shrink: 0;
}

.slash-title {
  font-weight: 600;
  color: var(--text-primary);
  white-space: nowrap;
  flex-shrink: 0;
}

.slash-desc {
  color: var(--text-muted);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.instant-strip {
  display: flex;
  flex-direction: column;
  gap: 5px;
  margin-bottom: 7px;
}

.instant-card {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 6px 10px;
  border-radius: 9px;
  background: var(--bg-surface);
  border: 1px solid var(--border-strong);
  box-shadow: var(--specular);
}

.instant-left {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
}

.instant-badge {
  font-size: 10.5px;
  font-weight: 600;
  padding: 2px 7px;
  border-radius: 6px;
  background: rgba(52, 211, 153, 0.15);
  color: var(--success);
  white-space: nowrap;
  flex-shrink: 0;
}

.instant-badge.web {
  background: var(--skin-accent-soft);
  color: var(--skin-accent);
}

.instant-swatch {
  width: 14px;
  height: 14px;
  border-radius: 4px;
  border: 1px solid var(--border-strong);
  flex-shrink: 0;
}

.instant-text {
  display: flex;
  flex-direction: column;
  min-width: 0;
  line-height: 1.3;
}

.instant-title {
  font-family: var(--font-mono);
  font-size: 12px;
  font-weight: 600;
  color: var(--text-primary);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.instant-sub {
  font-size: 10.5px;
  color: var(--text-muted);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.instant-actions {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  flex-shrink: 0;
}

.inst-btn {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  height: 24px;
  padding: 0 8px;
  border-radius: 6px;
  border: 1px solid var(--border-subtle);
  background: var(--bg-elevated);
  color: var(--text-secondary);
  font-size: 11px;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.13s ease;
}

.inst-btn:hover {
  border-color: var(--border-strong);
  color: var(--text-primary);
}

.inst-btn.primary {
  background: var(--skin-accent-soft);
  border-color: transparent;
  color: var(--skin-accent);
  font-weight: 600;
}

.inst-btn.primary:hover {
  border-color: var(--skin-accent);
}

.attach-strip {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 7px;
  padding: 0 2px;
}

.attach-item {
  position: relative;
  width: 54px;
  height: 54px;
  border-radius: 9px;
  overflow: hidden;
  border: 1px solid var(--border-strong);
  background: var(--bg-surface);
}

.image-lightbox {
  position: fixed;
  inset: 0;
  z-index: 1000;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 28px;
  background: rgba(0, 0, 0, 0.78);
  backdrop-filter: blur(4px);
  cursor: zoom-out;
}

.image-lightbox img {
  max-width: 100%;
  max-height: 100%;
  object-fit: contain;
  border-radius: 10px;
  box-shadow: 0 12px 40px rgba(0, 0, 0, 0.5);
  cursor: default;
}

.lightbox-close {
  position: absolute;
  top: 12px;
  right: 12px;
  width: 30px;
  height: 30px;
  display: flex;
  align-items: center;
  justify-content: center;
  border: none;
  border-radius: 50%;
  background: rgba(255, 255, 255, 0.14);
  color: #fff;
  cursor: pointer;
}

.lightbox-close:hover {
  background: rgba(255, 255, 255, 0.26);
}

.attach-item img {
  cursor: zoom-in;
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
}

.attach-remove {
  position: absolute;
  top: 3px;
  right: 3px;
  width: 16px;
  height: 16px;
  border-radius: 50%;
  border: none;
  background: rgba(0, 0, 0, 0.72);
  color: #fff;
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
}

.composer-box {
  display: flex;
  align-items: center;
  gap: 8px;
  min-height: 44px;
  background: var(--bg-surface);
  border: 1px solid var(--border-strong);
  box-shadow: var(--specular);
  border-radius: 12px;
  padding: 7px 8px 7px 9px;
  transition: border-color 0.16s ease, box-shadow 0.16s ease;
}

.composer-box.multiline {
  align-items: flex-end;
  padding-top: 10px;
  padding-bottom: 10px;
}

.composer-box:focus-within {
  border-color: var(--skin-composer-focus);
  box-shadow: 0 0 0 3px var(--skin-composer-ring), var(--specular);
}

.attach-btn {
  width: 28px;
  height: 28px;
  border-radius: 7px;
  border: none;
  background: transparent;
  color: var(--text-muted);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  flex-shrink: 0;
  transition: all 0.14s ease;
}

.attach-btn:hover {
  background: var(--bg-hover);
  color: var(--text-primary);
}

.composer-box textarea {
  flex: 1;
  background: transparent;
  border: none;
  outline: none;
  resize: none;
  padding: 0;
  margin: 0;
  height: 22px;
  font-size: 14px;
  line-height: 22px;
  max-height: 136px;
  color: var(--text-primary);
  overflow-y: auto;
}

.composer-box textarea::placeholder {
  color: var(--text-muted);
}

.submit-btn {
  width: 28px;
  height: 28px;
  border-radius: 8px;
  border: none;
  background: var(--skin-accent);
  color: var(--skin-accent-fg);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  flex-shrink: 0;
  transition: all 0.14s ease;
}

.submit-btn:hover:not(:disabled) {
  filter: brightness(1.08);
}

.submit-btn:disabled {
  background: var(--bg-elevated);
  color: var(--text-muted);
  cursor: not-allowed;
}

.submit-btn.stop {
  position: relative;
  border-radius: 50%;
  background: var(--bg-elevated);
  border: 1px solid var(--border-subtle);
  color: var(--text-primary);
}

.stop-ring {
  position: absolute;
  inset: -1px;
  border-radius: 50%;
  border: 1.5px solid transparent;
  border-top-color: var(--skin-accent);
  border-right-color: var(--skin-accent-soft);
  animation: spinRing 0.9s linear infinite;
  pointer-events: none;
}

.stop-glyph {
  width: 8px;
  height: 8px;
  border-radius: 2px;
  background: var(--text-secondary);
  transition: background 0.14s ease, transform 0.14s ease;
}

.submit-btn.stop:hover {
  background: var(--bg-active);
  border-color: var(--border-strong);
}

.submit-btn.stop:hover .stop-glyph {
  background: var(--text-primary);
  transform: scale(0.92);
}

@keyframes spinRing {
  to {
    transform: rotate(360deg);
  }
}

/* Bottom Action Bar */
.action-bar {
  container-type: inline-size;
  container-name: actionbar;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  height: 34px;
  padding: 0 13px;
  background: var(--bg-surface);
  border-top: 1px solid var(--border-subtle);
  font-size: 11.5px;
  color: var(--text-muted);
  user-select: none;
  white-space: nowrap;
  overflow: hidden;
  flex-shrink: 0;
}

.bar-left,
.bar-right {
  display: flex;
  align-items: center;
  gap: 7px;
  white-space: nowrap;
}

.bar-left {
  min-width: 0;
  flex-shrink: 1;
}

.bar-right {
  flex-shrink: 0;
}

.status-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--success);
  flex-shrink: 0;
}

.status-dot.busy {
  background: var(--skin-accent);
  animation: pulseBusy 1s infinite;
}

.bar-label {
  font-weight: 500;
  color: var(--text-secondary);
  white-space: nowrap;
  flex-shrink: 0;
}

.hotkey-readout {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  white-space: nowrap;
  flex-shrink: 0;
}

.action-hint {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  white-space: nowrap;
  flex-shrink: 0;
}

.bar-sep {
  width: 1px;
  height: 11px;
  background: var(--border-subtle);
  flex-shrink: 0;
}

@container actionbar (max-width: 650px) {
  .hint-speak,
  .sep-speak {
    display: none;
  }
}

@container actionbar (max-width: 540px) {
  .hint-clear,
  .sep-clear {
    display: none;
  }
}

@container actionbar (max-width: 450px) {
  .hint-copy,
  .sep-copy {
    display: none;
  }
}

@container actionbar (max-width: 360px) {
  .hotkey-readout {
    display: none;
  }
}

@media (max-width: 650px) {
  .hint-speak,
  .sep-speak {
    display: none;
  }
}

@media (max-width: 540px) {
  .hint-clear,
  .sep-clear {
    display: none;
  }
}

@media (max-width: 450px) {
  .hint-copy,
  .sep-copy {
    display: none;
  }
}

@media (max-width: 360px) {
  .hotkey-readout {
    display: none;
  }
}
</style>
