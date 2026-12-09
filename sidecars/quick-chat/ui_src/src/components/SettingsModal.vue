<script setup lang="ts">
import { ref, computed, watch, onBeforeUnmount } from 'vue'
import {
  X,
  Plus,
  Trash2,
  Check,
  Keyboard,
  Sliders,
  Layers,
  Zap,
  Palette,
  Moon,
  Sun,
  ZoomIn,
  RotateCcw,
  Globe,
  Sparkles,
  ChevronDown,
  ExternalLink,
  MessageSquare,
  MousePointerClick,
  PanelTop,
  Puzzle,
  FolderOpen,
  RefreshCw,
  FileCode2,
} from 'lucide-vue-next'
import PresetIcon from './PresetIcon.vue'
import CustomSelect, { type SelectOption } from './CustomSelect.vue'
import HotkeyRecorder from './HotkeyRecorder.vue'
import { LOCAL_SLASH_COMMANDS, STARTER_CUSTOM_PLUGINS } from '../utils/localTools'
import {
  COMPANY_SHORTCUT_TEMPLATES,
  DEFAULT_SELECTION_ACTIONS,
  DEFAULT_WEB_SHORTCUTS,
  resolveShortcutUrl,
} from '../utils/webShortcuts'
import {
  THEME_SKINS,
  type AppSettings,
  type CustomSlashPlugin,
  type ExternalPluginMeta,
  type ModelOption,
  type Preset,
  type SelectionAction,
  type ThemeSkin,
  type WebShortcut,
} from '../types'

const props = defineProps<{
  settings: AppSettings
  models: ModelOption[]
  externalPlugins?: ExternalPluginMeta[]
  pluginsDir?: string
  hotkeyError: string | null
  translateHotkeyError: string | null
}>()

const emit = defineEmits<{
  (e: 'close'): void
  (e: 'save', nextSettings: AppSettings): void
  (e: 'preview-theme', skin: ThemeSkin): void
  (e: 'preview-zoom', zoom: number, scaleWindow: boolean): void
  (e: 'reload-plugins'): void
}>()

type NavSection = 'presets' | 'shortcuts' | 'tools' | 'selection' | 'appearance' | 'general'

const activeTab = ref<NavSection>('presets')
const toolsSubTab = ref<'builtin' | 'plugins'>('builtin')
const draft = ref<AppSettings>(JSON.parse(JSON.stringify(props.settings)))
if (typeof draft.value.uiZoom !== 'number') draft.value.uiZoom = 100
if (typeof draft.value.scaleWindowWithZoom !== 'boolean') draft.value.scaleWindowWithZoom = true
if (!draft.value.selectionActionMode) draft.value.selectionActionMode = 'tooltip'
if (!Array.isArray(draft.value.webShortcuts)) {
  draft.value.webShortcuts = JSON.parse(JSON.stringify(DEFAULT_WEB_SHORTCUTS))
}
if (!Array.isArray(draft.value.selectionActions) || draft.value.selectionActions.length === 0) {
  draft.value.selectionActions = JSON.parse(JSON.stringify(DEFAULT_SELECTION_ACTIONS))
}
if (!Array.isArray(draft.value.disabledLocalTools)) {
  draft.value.disabledLocalTools = []
}
if (!Array.isArray(draft.value.customPlugins)) {
  draft.value.customPlugins = []
}

const initialSnapshot = JSON.stringify(draft.value)
const hasChanges = computed(() => JSON.stringify(draft.value) !== initialSnapshot)

const selectedPresetId = ref<string>(draft.value.presets[0]?.id || '')
const selectedShortcutId = ref<string>(draft.value.webShortcuts[0]?.id || '')
const selectedActionId = ref<string>(draft.value.selectionActions[0]?.id || '')
const selectedPluginId = ref<string>(draft.value.customPlugins[0]?.id || '')

const showTemplateMenu = ref(false)
const showPluginTemplateMenu = ref(false)
const showShortcutAdvanced = ref(false)
const testQuery = ref('Vue 3')
const zoomPresets = [80, 90, 100, 110, 125]

const navMeta: Record<NavSection, { title: string; subtitle: string }> = {
  presets: {
    title: '主題與角色',
    subtitle: '為不同工作場景建立獨立對話分頁與專屬 System Prompt',
  },
  shortcuts: {
    title: '快捷網址',
    subtitle: '輸入 /關鍵字 搜尋詞，按 Enter 直接在瀏覽器開啟（零 AI 額度消耗）',
  },
  tools: {
    title: '斜線工具與擴充',
    subtitle: '開關內建轉換工具，並自訂 AI 指令、文字片段或載入外部 Python / JSON Plugins',
  },
  selection: {
    title: '反白動作',
    subtitle: '在任何視窗反白文字後按熱鍵，快速翻譯、潤飾或除錯，結果可一鍵貼回原視窗',
  },
  appearance: {
    title: '外觀與縮放',
    subtitle: '即時預覽介面縮放比例與 12 款暗色 / 亮色風格主題',
  },
  general: {
    title: '熱鍵與效能',
    subtitle: '設定全域快捷鍵、視窗收合行為、預設模型與預熱加速',
  },
}

const accentPalette = ['#60A5FA', '#F472B6', '#00F0FF', '#4ADE80', '#A78BFA', '#F59E0B', '#FB7185']
const iconOptions = [
  'languages',
  'message-circle',
  'terminal',
  'pen-line',
  'book-open',
  'brain',
  'zap',
  'target',
  'search',
  'sparkles',
  'code-2',
  'compass',
  'file-text',
  'feather',
  'globe',
  'wand-2',
]

const darkSkins = computed(() => THEME_SKINS.filter((s) => !s.isLight))
const lightSkins = computed(() => THEME_SKINS.filter((s) => s.isLight))

const defaultModelOptions = computed<SelectOption[]>(() =>
  props.models.map((m) => ({ value: m.slug, label: m.label }))
)

const presetModelOptions = computed<SelectOption[]>(() => [
  { value: '', label: `跟隨預設 (${draft.value.defaultModel})` },
  ...props.models.map((m) => ({ value: m.slug, label: m.label })),
])

const actionPresetOptions = computed<SelectOption[]>(() =>
  draft.value.presets.map((p) => ({ value: p.id, label: p.name || p.id }))
)

const idleOptions: SelectOption[] = [
  { value: 15, label: '15 分鐘' },
  { value: 30, label: '30 分鐘（推薦）' },
  { value: 60, label: '60 分鐘' },
  { value: 0, label: '停用自動回收' },
]

const selectedPreset = computed<Preset | undefined>(() =>
  draft.value.presets.find((p) => p.id === selectedPresetId.value)
)

const selectedShortcut = computed<WebShortcut | undefined>(() =>
  draft.value.webShortcuts.find((s) => s.id === selectedShortcutId.value)
)

const selectedShortcutPreview = computed(() => {
  if (!selectedShortcut.value) return ''
  return resolveShortcutUrl(selectedShortcut.value, testQuery.value)
})

const selectedAction = computed<SelectionAction | undefined>(() =>
  draft.value.selectionActions.find((a) => a.id === selectedActionId.value)
)

const selectedPlugin = computed<CustomSlashPlugin | undefined>(() =>
  draft.value.customPlugins.find((p) => p.id === selectedPluginId.value)
)

const enabledToolCount = computed(() => {
  const dis = new Set((draft.value.disabledLocalTools || []).map((x) => x.toLowerCase()))
  const builtInOn = LOCAL_SLASH_COMMANDS.filter((t) => !dis.has(t.cmd)).length
  const customOn = draft.value.customPlugins.filter((p) => p.enabled).length
  const extOn = (props.externalPlugins || []).filter(
    (e) => !e.error && !dis.has(e.id.toLowerCase())
  ).length
  return builtInOn + customOn + extOn
})

function isToolEnabled(key: string): boolean {
  return !(draft.value.disabledLocalTools || []).includes(key.toLowerCase())
}

function toggleLocalTool(key: string) {
  const k = key.toLowerCase()
  const idx = draft.value.disabledLocalTools.indexOf(k)
  if (idx === -1) {
    draft.value.disabledLocalTools.push(k)
  } else {
    draft.value.disabledLocalTools.splice(idx, 1)
  }
}

function setBuiltInToolsPreset(mode: 'all' | 'essential' | 'none') {
  const extDisabled = draft.value.disabledLocalTools.filter(
    (k) => !LOCAL_SLASH_COMMANDS.some((t) => t.cmd === k)
  )
  if (mode === 'all') {
    draft.value.disabledLocalTools = extDisabled
  } else if (mode === 'none') {
    draft.value.disabledLocalTools = [...extDisabled, ...LOCAL_SLASH_COMMANDS.map((t) => t.cmd)]
  } else {
    const essential = new Set(['ts', 'jwt', 'json', 'b64', 'b64d', 'url', 'urld', 'calc', 'uuid'])
    draft.value.disabledLocalTools = [
      ...extDisabled,
      ...LOCAL_SLASH_COMMANDS.filter((t) => !essential.has(t.cmd)).map((t) => t.cmd),
    ]
  }
}

function addCustomPlugin(tpl?: Omit<CustomSlashPlugin, 'id'>) {
  const id = `plug-${Date.now()}-${Math.random().toString(36).slice(2, 5)}`
  const item: CustomSlashPlugin = tpl
    ? { id, ...tpl }
    : {
        id,
        cmd: 'mycmd',
        name: '自訂斜線指令',
        description: '自訂 AI 提示詞或文字片段',
        kind: 'prompt',
        enabled: true,
        presetId: draft.value.presets[0]?.id || 'casual',
        template: '請幫我處理以下內容：\n\n{{input}}',
        autoCopy: true,
      }
  draft.value.customPlugins.push(item)
  selectedPluginId.value = id
  showPluginTemplateMenu.value = false
}

function deleteCustomPlugin(id: string) {
  const idx = draft.value.customPlugins.findIndex((p) => p.id === id)
  if (idx === -1) return
  draft.value.customPlugins.splice(idx, 1)
  selectedPluginId.value = draft.value.customPlugins[Math.max(0, idx - 1)]?.id || ''
}

function appendPluginToken(token: string) {
  if (!selectedPlugin.value) return
  selectedPlugin.value.template = `${selectedPlugin.value.template}${token}`
}

async function handleOpenPluginsFolder() {
  await window.pywebview?.api?.open_plugins_folder?.()
}

async function handleCreateExamplePlugin() {
  const res = await window.pywebview?.api?.create_example_plugin?.()
  if (res?.ok) {
    emit('reload-plugins')
  }
}

watch(selectedShortcut, (sc) => {
  if (!sc) return
  showShortcutAdvanced.value = Boolean(sc.autoPattern?.trim())
  testQuery.value = sc.autoPattern?.includes('-') ? 'PROJ-123' : sc.autoPattern?.includes('#') ? '#12345' : 'Vue 3'
})

const startersText = computed({
  get: () => (selectedPreset.value?.starters || []).join('\n'),
  set: (val: string) => {
    if (!selectedPreset.value) return
    selectedPreset.value.starters = val
      .split('\n')
      .map((s) => s.trim())
      .filter(Boolean)
      .slice(0, 4)
  },
})

function pickTheme(skinId: ThemeSkin) {
  draft.value.theme = skinId
  emit('preview-theme', skinId)
}

function updateDraftZoom(nextZoom: number, commitPreview = true) {
  const clamped = Math.max(70, Math.min(150, Math.round(nextZoom)))
  draft.value.uiZoom = clamped
  if (commitPreview) {
    emit('preview-zoom', clamped, draft.value.scaleWindowWithZoom)
  }
}

function onZoomSliderInput(e: Event) {
  const val = Number((e.target as HTMLInputElement).value)
  // Only update numeric readout while dragging so the window/slider never jumps under the cursor
  if (!Number.isNaN(val)) updateDraftZoom(val, false)
}

function onZoomSliderCommit(e: Event) {
  const val = Number((e.target as HTMLInputElement).value)
  if (!Number.isNaN(val)) updateDraftZoom(val, true)
}

function toggleScaleWindowWithZoom() {
  draft.value.scaleWindowWithZoom = !draft.value.scaleWindowWithZoom
  emit('preview-zoom', draft.value.uiZoom, draft.value.scaleWindowWithZoom)
}

function addPreset() {
  const id = `preset-${Date.now()}`
  draft.value.presets.push({
    id,
    name: '新主題',
    icon: 'sparkles',
    accent: accentPalette[draft.value.presets.length % accentPalette.length],
    description: '自訂快速提問主題',
    systemPrompt: '你是一位簡潔、專業且樂於助人的繁體中文助手。請直接針對重點回答。',
    model: '',
    starters: ['幫我整理這段重點', '用簡單的方式解釋這個概念'],
  })
  selectedPresetId.value = id
}

function deletePreset(id: string) {
  if (draft.value.presets.length <= 1) return
  const idx = draft.value.presets.findIndex((p) => p.id === id)
  if (idx === -1) return
  draft.value.presets.splice(idx, 1)
  if (draft.value.activePresetId === id) {
    draft.value.activePresetId = draft.value.presets[0].id
  }
  selectedPresetId.value = draft.value.presets[Math.max(0, idx - 1)].id
}

function addWebShortcut(template?: Omit<WebShortcut, 'id'>) {
  const id = `ws-${Date.now()}-${Math.random().toString(36).slice(2, 5)}`
  const item: WebShortcut = template
    ? { id, ...template }
    : {
        id,
        keyword: 'my',
        name: '自訂網址',
        urlTemplate: 'https://example.com/search?q={q}',
        homeUrl: '',
        autoPattern: '',
      }
  draft.value.webShortcuts.push(item)
  selectedShortcutId.value = id
  showTemplateMenu.value = false
}

function deleteWebShortcut(id: string) {
  const idx = draft.value.webShortcuts.findIndex((s) => s.id === id)
  if (idx === -1) return
  draft.value.webShortcuts.splice(idx, 1)
  selectedShortcutId.value = draft.value.webShortcuts[Math.max(0, idx - 1)]?.id || ''
}

function appendUrlToken(token: '{q}' | '{raw}') {
  if (!selectedShortcut.value) return
  selectedShortcut.value.urlTemplate = `${selectedShortcut.value.urlTemplate}${token}`
}

function testOpenShortcut() {
  const url = selectedShortcutPreview.value
  if (!url) return
  if (window.pywebview?.api?.open_url) {
    window.pywebview.api.open_url(url)
  } else {
    window.open(url, '_blank', 'noopener')
  }
}

function addSelectionAction() {
  const id = `act-${Date.now()}`
  draft.value.selectionActions.push({
    id,
    name: '新動作',
    description: '自訂反白文字處理指令',
    icon: 'sparkles',
    presetId: draft.value.presets[0]?.id || 'translate',
    outputMode: 'replace',
    prompt: '請用繁體中文簡潔處理以下內容：',
  })
  selectedActionId.value = id
}

function deleteSelectionAction(id: string) {
  if (draft.value.selectionActions.length <= 1) return
  const idx = draft.value.selectionActions.findIndex((a) => a.id === id)
  if (idx === -1) return
  draft.value.selectionActions.splice(idx, 1)
  selectedActionId.value = draft.value.selectionActions[Math.max(0, idx - 1)]?.id || ''
}

// Drag-to-reorder for selection action chips (order = 1-9 quick keys).
// Pointer-based (not native HTML5 DnD): the chip lifts into a floating ghost that
// follows the pointer while the others slide out of the way live (FLIP via
// TransitionGroup), leaving a dashed slot where it will land. All geometry uses
// offsetLeft/offsetTop in the bar's own CSS pixels, so it stays correct under the
// root `zoom` and ignores in-flight FLIP transforms (no swap jitter).
interface ChipSortState {
  id: string
  pointerId: number
  startX: number
  startY: number
  active: boolean
  settling: boolean
  grabX: number
  grabY: number
  x: number
  y: number
  w: number
}

const actionBarEl = ref<HTMLElement | null>(null)
const chipEls = new Map<string, HTMLElement>()
const chipSort = ref<ChipSortState | null>(null)
let suppressChipClick = false
let settleTimer: number | undefined

const sortingActionIndex = computed(() =>
  chipSort.value ? draft.value.selectionActions.findIndex((a) => a.id === chipSort.value!.id) : -1,
)
const sortingAction = computed(() =>
  sortingActionIndex.value >= 0 ? draft.value.selectionActions[sortingActionIndex.value] : null,
)

function setChipEl(id: string, el: unknown) {
  if (el instanceof HTMLElement) chipEls.set(id, el)
  else chipEls.delete(id)
}

function toBarPoint(e: PointerEvent): { x: number; y: number } | null {
  const bar = actionBarEl.value
  if (!bar) return null
  const rect = bar.getBoundingClientRect()
  const scale = bar.offsetWidth ? rect.width / bar.offsetWidth : 1
  return { x: (e.clientX - rect.left) / scale, y: (e.clientY - rect.top) / scale }
}

function onChipPointerDown(e: PointerEvent, id: string) {
  if (e.button !== 0 || chipSort.value?.settling) return
  if ((e.target as HTMLElement).closest('.chip-remove')) return
  const p = toBarPoint(e)
  if (!p) return
  window.clearTimeout(settleTimer)
  chipSort.value = {
    id, pointerId: e.pointerId, startX: p.x, startY: p.y,
    active: false, settling: false, grabX: 0, grabY: 0, x: 0, y: 0, w: 0,
  }
  window.addEventListener('pointermove', onChipPointerMove)
  window.addEventListener('pointerup', onChipPointerUp)
  window.addEventListener('pointercancel', onChipPointerCancel)
}

function onChipPointerMove(e: PointerEvent) {
  const st = chipSort.value
  if (!st || e.pointerId !== st.pointerId || st.settling) return
  const p = toBarPoint(e)
  if (!p) return
  if (!st.active) {
    if (Math.hypot(p.x - st.startX, p.y - st.startY) < 4) return
    const el = chipEls.get(st.id)
    if (!el) return
    st.active = true
    st.w = el.offsetWidth
    st.grabX = st.startX - el.offsetLeft
    st.grabY = st.startY - el.offsetTop
  }
  e.preventDefault()
  st.x = p.x - st.grabX
  st.y = p.y - st.grabY
  reorderUnderPointer(st, p)
}

// Hit-test with the pointer itself (not the ghost's centre): wherever the user grabbed
// the chip, the slot follows the cursor. Positions are final layout offsets, so
// in-flight FLIP transforms never cause a swap back-and-forth.
function reorderUnderPointer(st: ChipSortState, p: { x: number; y: number }) {
  const list = draft.value.selectionActions
  const from = list.findIndex((a) => a.id === st.id)
  if (from === -1) return
  let to = -1
  let first: { idx: number; left: number } | null = null
  let last: { idx: number; right: number } | null = null
  for (let i = 0; i < list.length; i++) {
    const el = chipEls.get(list[i].id)
    if (!el) continue
    const top = el.offsetTop
    if (p.y < top - 6 || p.y > top + el.offsetHeight + 6) continue
    const left = el.offsetLeft
    const right = left + el.offsetWidth
    if (!first || left < first.left) first = { idx: i, left }
    if (!last || right > last.right) last = { idx: i, right }
    if (i === from) {
      if (p.x >= left && p.x <= right) return
      continue
    }
    if (p.x >= left && p.x <= right) {
      const before = p.x < left + el.offsetWidth / 2
      to = before ? (i < from ? i : i - 1) : i < from ? i + 1 : i
      break
    }
  }
  if (to === -1 && first && p.x < first.left) to = first.idx <= from ? first.idx : first.idx - 1
  if (to === -1 && last && p.x > last.right) to = last.idx >= from ? last.idx : last.idx + 1
  if (to === -1 || to === from) return
  const [moved] = list.splice(from, 1)
  list.splice(to, 0, moved)
}

function onChipPointerUp(e: PointerEvent) {
  const st = chipSort.value
  if (!st || e.pointerId !== st.pointerId) return
  detachChipListeners()
  if (!st.active) {
    chipSort.value = null
    return
  }
  // Fast flicks may deliver the final position only with pointerup.
  const p = toBarPoint(e)
  if (p) {
    st.x = p.x - st.grabX
    st.y = p.y - st.grabY
    reorderUnderPointer(st, p)
  }
  // Swallow the click that follows a drag so it doesn't count as a chip click.
  suppressChipClick = true
  window.setTimeout(() => (suppressChipClick = false), 0)
  selectedActionId.value = st.id
  // Glide the ghost into its slot, then drop it.
  const el = chipEls.get(st.id)
  st.settling = true
  if (el) {
    st.x = el.offsetLeft
    st.y = el.offsetTop
  }
  settleTimer = window.setTimeout(() => (chipSort.value = null), 170)
}

function onChipPointerCancel() {
  detachChipListeners()
  chipSort.value = null
}

function onChipClickCapture(e: MouseEvent) {
  if (!suppressChipClick) return
  e.stopPropagation()
  e.preventDefault()
}

function detachChipListeners() {
  window.removeEventListener('pointermove', onChipPointerMove)
  window.removeEventListener('pointerup', onChipPointerUp)
  window.removeEventListener('pointercancel', onChipPointerCancel)
}

function moveSelectionAction(id: string, delta: number) {
  const list = draft.value.selectionActions
  const from = list.findIndex((a) => a.id === id)
  const to = from + delta
  if (from === -1 || to < 0 || to >= list.length) return
  const [moved] = list.splice(from, 1)
  list.splice(to, 0, moved)
}

onBeforeUnmount(() => {
  detachChipListeners()
  window.clearTimeout(settleTimer)
})

function handleSave() {
  emit('save', JSON.parse(JSON.stringify(draft.value)))
}
</script>

<template>
  <div
    class="modal-backdrop"
    @mousedown.self="emit('close')"
    @click="showTemplateMenu = false; showPluginTemplateMenu = false"
  >
    <div class="modal-card">
      <div class="modal-shell">
        <!-- Left Navigation Rail -->
        <aside class="nav-rail">
          <div class="nav-brand">設定</div>
          <nav class="nav-list">
            <button
              type="button"
              class="nav-item"
              :class="{ active: activeTab === 'presets' }"
              @click="activeTab = 'presets'"
            >
              <Layers :size="14" />
              <span>主題與角色</span>
            </button>
            <button
              type="button"
              class="nav-item"
              :class="{ active: activeTab === 'shortcuts' }"
              @click="activeTab = 'shortcuts'"
            >
              <Globe :size="14" />
              <span>快捷網址</span>
              <span class="nav-count">{{ draft.webShortcuts.length }}</span>
            </button>
            <button
              type="button"
              class="nav-item"
              :class="{ active: activeTab === 'tools' }"
              @click="activeTab = 'tools'"
            >
              <Puzzle :size="14" />
              <span>工具與擴充</span>
              <span class="nav-count">{{ enabledToolCount }}</span>
            </button>
            <button
              type="button"
              class="nav-item"
              :class="{ active: activeTab === 'selection' }"
              @click="activeTab = 'selection'"
            >
              <Sparkles :size="14" />
              <span>反白動作</span>
              <span class="nav-count">{{ draft.selectionActions.length }}</span>
            </button>
            <button
              type="button"
              class="nav-item"
              :class="{ active: activeTab === 'appearance' }"
              @click="activeTab = 'appearance'"
            >
              <Palette :size="14" />
              <span>外觀與縮放</span>
            </button>
            <button
              type="button"
              class="nav-item"
              :class="{ active: activeTab === 'general' }"
              @click="activeTab = 'general'"
            >
              <Sliders :size="14" />
              <span>熱鍵與效能</span>
            </button>
          </nav>
        </aside>

        <!-- Right Content Pane -->
        <div class="content-pane">
          <header class="pane-header">
            <div class="pane-heading">
              <h2>{{ navMeta[activeTab].title }}</h2>
              <p>{{ navMeta[activeTab].subtitle }}</p>
            </div>
            <button type="button" class="icon-close" @click="emit('close')" title="關閉 (Esc)">
              <X :size="15" />
            </button>
          </header>

          <!-- SECTION 1: Presets -->
          <div v-if="activeTab === 'presets'" class="pane-body">
            <div class="chip-bar">
              <button
                v-for="p in draft.presets"
                :key="p.id"
                type="button"
                class="entity-chip"
                :class="{ active: p.id === selectedPresetId }"
                @click="selectedPresetId = p.id"
              >
                <span
                  class="mini-badge"
                  :style="{ color: p.accent, background: p.accent + '1e', borderColor: p.accent + '40' }"
                >
                  <PresetIcon :name="p.icon" :size="11" />
                </span>
                <span>{{ p.name || '未命名' }}</span>
              </button>
              <button type="button" class="entity-chip add" @click="addPreset">
                <Plus :size="12" />
                <span>新增主題</span>
              </button>
            </div>

            <div v-if="selectedPreset" class="editor-stack">
              <div class="two-col">
                <label class="field">
                  <span>主題名稱</span>
                  <input v-model="selectedPreset.name" type="text" placeholder="例如：翻譯、閒聊" />
                </label>
                <label class="field">
                  <span>一句話簡介</span>
                  <input v-model="selectedPreset.description" type="text" placeholder="顯示於空白起始頁" />
                </label>
              </div>

              <div class="field">
                <span>圖示</span>
                <div class="icon-grid">
                  <button
                    v-for="ic in iconOptions"
                    :key="ic"
                    type="button"
                    class="icon-choice"
                    :class="{ selected: selectedPreset.icon === ic }"
                    :style="
                      selectedPreset.icon === ic
                        ? {
                            color: selectedPreset.accent,
                            borderColor: selectedPreset.accent + '80',
                            background: selectedPreset.accent + '1a',
                          }
                        : {}
                    "
                    @click="selectedPreset.icon = ic"
                  >
                    <PresetIcon :name="ic" :size="14" />
                  </button>
                </div>
              </div>

              <div class="two-col">
                <div class="field">
                  <span>徽章色</span>
                  <div class="swatch-row">
                    <button
                      v-for="color in accentPalette"
                      :key="color"
                      type="button"
                      class="swatch"
                      :class="{ selected: selectedPreset.accent === color }"
                      :style="{ background: color }"
                      @click="selectedPreset.accent = color"
                    />
                  </div>
                </div>
                <div class="field">
                  <span>專屬模型</span>
                  <CustomSelect
                    :model-value="selectedPreset.model"
                    :options="presetModelOptions"
                    @update:model-value="(v) => (selectedPreset!.model = String(v))"
                  />
                </div>
              </div>

              <label class="field">
                <span>System Prompt（角色與回覆規則）</span>
                <textarea
                  v-model="selectedPreset.systemPrompt"
                  rows="4"
                  placeholder="設定這個主題的回答風格與規則..."
                />
              </label>

              <label class="field">
                <span>快速範例指令（每行一則，最多 4 則）</span>
                <textarea
                  v-model="startersText"
                  rows="2"
                  placeholder="翻成自然英文：...&#10;幫我潤飾這句話：..."
                />
              </label>

              <div v-if="draft.presets.length > 1" class="editor-footer">
                <button type="button" class="delete-btn" @click="deletePreset(selectedPreset.id)">
                  <Trash2 :size="12" />
                  <span>刪除此主題</span>
                </button>
              </div>
            </div>
          </div>

          <!-- SECTION 2: Web Shortcuts -->
          <div v-else-if="activeTab === 'shortcuts'" class="pane-body">
            <div class="chip-bar">
              <button
                v-for="sc in draft.webShortcuts"
                :key="sc.id"
                type="button"
                class="entity-chip"
                :class="{ active: sc.id === selectedShortcutId }"
                @click="selectedShortcutId = sc.id"
              >
                <span class="kw-badge">/{{ sc.keyword || '?' }}</span>
                <span>{{ sc.name || '未命名' }}</span>
              </button>

              <button type="button" class="entity-chip add" @click="addWebShortcut()">
                <Plus :size="12" />
                <span>自訂新增</span>
              </button>

              <div class="tpl-anchor" @click.stop>
                <button
                  type="button"
                  class="entity-chip tpl-trigger"
                  :class="{ active: showTemplateMenu }"
                  @click="showTemplateMenu = !showTemplateMenu"
                >
                  <span>常用範本</span>
                  <ChevronDown :size="12" />
                </button>
                <div v-if="showTemplateMenu" class="tpl-dropdown">
                  <div class="tpl-head">點選即可加入並自訂公司網域</div>
                  <button
                    v-for="tpl in COMPANY_SHORTCUT_TEMPLATES"
                    :key="tpl.keyword"
                    type="button"
                    class="tpl-item"
                    @click="addWebShortcut(tpl)"
                  >
                    <span class="kw-badge">/{{ tpl.keyword }}</span>
                    <span class="tpl-name">{{ tpl.name }}</span>
                  </button>
                </div>
              </div>
            </div>

            <div v-if="selectedShortcut" class="editor-stack">
              <div class="two-col">
                <label class="field">
                  <span>顯示名稱</span>
                  <input
                    v-model="selectedShortcut.name"
                    type="text"
                    placeholder="例如：Google 搜尋、公司 Jira"
                  />
                </label>
                <label class="field">
                  <span>觸發指令</span>
                  <div class="prefix-input">
                    <span class="input-prefix">/</span>
                    <input
                      v-model="selectedShortcut.keyword"
                      type="text"
                      placeholder="g、jira、wiki"
                    />
                  </div>
                </label>
              </div>

              <div class="field">
                <div class="field-head-row">
                  <span>搜尋網址模板</span>
                  <div class="token-helpers">
                    <button
                      type="button"
                      class="token-pill"
                      title="自動 URL 編碼的搜尋關鍵字（適用一般搜尋框）"
                      @click="appendUrlToken('{q}')"
                    >
                      + {q} 搜尋詞
                    </button>
                    <button
                      type="button"
                      class="token-pill"
                      title="原樣填入文字（適用 Jira 工單號、路徑等）"
                      @click="appendUrlToken('{raw}')"
                    >
                      + {raw} 原文
                    </button>
                  </div>
                </div>
                <input
                  v-model="selectedShortcut.urlTemplate"
                  type="text"
                  placeholder="https://www.google.com/search?q={q}"
                />
              </div>

              <!-- Interactive Live Preview -->
              <div class="preview-card">
                <div class="preview-top">
                  <span class="preview-cmd-label">
                    即時預覽：<code>/{{ selectedShortcut.keyword || 'kw' }}</code>
                  </span>
                  <input
                    v-model="testQuery"
                    type="text"
                    class="preview-test-input"
                    placeholder="輸入測試關鍵字"
                  />
                  <button
                    type="button"
                    class="preview-open-btn"
                    title="在瀏覽器實際開啟測試"
                    @click="testOpenShortcut"
                  >
                    <ExternalLink :size="11" />
                    <span>測試開啟</span>
                  </button>
                </div>
                <div class="preview-url">{{ selectedShortcutPreview }}</div>
              </div>

              <!-- Collapsible Advanced Options -->
              <div class="adv-box">
                <button
                  type="button"
                  class="adv-toggle"
                  @click="showShortcutAdvanced = !showShortcutAdvanced"
                >
                  <span>進階選項（空白首頁・單號自動辨識）</span>
                  <ChevronDown :size="13" :class="{ rotated: showShortcutAdvanced }" />
                </button>
                <div v-if="showShortcutAdvanced" class="adv-body">
                  <label class="field">
                    <span>只打 /{{ selectedShortcut.keyword || '指令' }} 不帶字詞時開啟（選填）</span>
                    <input
                      v-model="selectedShortcut.homeUrl"
                      type="text"
                      placeholder="留空會自動開啟該網站首頁"
                    />
                  </label>
                  <div class="field">
                    <div class="field-head-row">
                      <span>貼上文字自動偵測（正規表示式，選填）</span>
                      <div class="token-helpers">
                        <button
                          type="button"
                          class="token-pill"
                          @click="selectedShortcut.autoPattern = '^[A-Z]{2,10}-\\d+$'"
                        >
                          Jira 單號
                        </button>
                        <button
                          type="button"
                          class="token-pill"
                          @click="selectedShortcut.autoPattern = '^#\\d{4,7}$'"
                        >
                          Redmine #單號
                        </button>
                      </div>
                    </div>
                    <input
                      v-model="selectedShortcut.autoPattern"
                      type="text"
                      placeholder="設定後，直接貼上 PROJ-123 免打指令就會出現開啟提示"
                    />
                  </div>
                </div>
              </div>

              <div class="editor-footer">
                <button
                  type="button"
                  class="delete-btn"
                  @click="deleteWebShortcut(selectedShortcut.id)"
                >
                  <Trash2 :size="12" />
                  <span>刪除此捷徑</span>
                </button>
              </div>
            </div>
            <div v-else class="empty-editor">
              尚無快捷網址，請點上方「自訂新增」或「常用範本」建立。
            </div>
          </div>

          <!-- SECTION 2B: Slash Tools & Custom Plugins -->
          <div v-else-if="activeTab === 'tools'" class="pane-body">
            <div class="subtab-bar">
              <div class="subtab-pills">
                <button
                  type="button"
                  class="subtab-btn"
                  :class="{ active: toolsSubTab === 'builtin' }"
                  @click="toolsSubTab = 'builtin'"
                >
                  <span>內建斜線工具</span>
                  <span class="subtab-count">{{ LOCAL_SLASH_COMMANDS.filter((t) => isToolEnabled(t.cmd)).length }} / {{ LOCAL_SLASH_COMMANDS.length }}</span>
                </button>
                <button
                  type="button"
                  class="subtab-btn"
                  :class="{ active: toolsSubTab === 'plugins' }"
                  @click="toolsSubTab = 'plugins'"
                >
                  <span>自訂擴充 Plugins</span>
                  <span class="subtab-count">{{ draft.customPlugins.length + (externalPlugins?.length || 0) }}</span>
                </button>
              </div>

              <div v-if="toolsSubTab === 'builtin'" class="bulk-btns">
                <button type="button" class="token-pill" @click="setBuiltInToolsPreset('all')">全部開啟</button>
                <button type="button" class="token-pill" @click="setBuiltInToolsPreset('essential')">精簡常用</button>
                <button type="button" class="token-pill" @click="setBuiltInToolsPreset('none')">全部關閉</button>
              </div>
            </div>

            <!-- Built-in 15 Local Tools Switch Grid -->
            <div v-if="toolsSubTab === 'builtin'" class="tools-grid">
              <div
                v-for="tool in LOCAL_SLASH_COMMANDS"
                :key="tool.cmd"
                class="tool-switch-card"
                :class="{ disabled: !isToolEnabled(tool.cmd) }"
                @click="toggleLocalTool(tool.cmd)"
              >
                <div class="tool-sw-top">
                  <span class="kw-badge">/{{ tool.cmd }}</span>
                  <button
                    type="button"
                    class="switch sm"
                    :class="{ on: isToolEnabled(tool.cmd) }"
                    role="switch"
                    :aria-checked="isToolEnabled(tool.cmd)"
                  >
                    <span class="switch-thumb" />
                  </button>
                </div>
                <div class="tool-sw-desc">{{ tool.description }}</div>
              </div>
            </div>

            <!-- Custom Plugins & External Plugins Folder -->
            <div v-else class="plugins-section">
              <div class="chip-bar">
                <button
                  v-for="plug in draft.customPlugins"
                  :key="plug.id"
                  type="button"
                  class="entity-chip"
                  :class="{ active: plug.id === selectedPluginId, muted: !plug.enabled }"
                  @click="selectedPluginId = plug.id"
                >
                  <span class="kw-badge">/{{ plug.cmd || '?' }}</span>
                  <span>{{ plug.name || '未命名' }}</span>
                </button>

                <button type="button" class="entity-chip add" @click="addCustomPlugin()">
                  <Plus :size="12" />
                  <span>新增自訂指令</span>
                </button>

                <div class="tpl-anchor" @click.stop>
                  <button
                    type="button"
                    class="entity-chip tpl-trigger"
                    :class="{ active: showPluginTemplateMenu }"
                    @click="showPluginTemplateMenu = !showPluginTemplateMenu"
                  >
                    <span>範本</span>
                    <ChevronDown :size="12" />
                  </button>
                  <div v-if="showPluginTemplateMenu" class="tpl-dropdown">
                    <div class="tpl-head">一鍵加入常用職場擴充</div>
                    <button
                      v-for="tpl in STARTER_CUSTOM_PLUGINS"
                      :key="tpl.cmd"
                      type="button"
                      class="tpl-item"
                      @click="addCustomPlugin(tpl)"
                    >
                      <span class="kw-badge">/{{ tpl.cmd }}</span>
                      <span class="tpl-name">{{ tpl.name }}</span>
                    </button>
                  </div>
                </div>
              </div>

              <div v-if="selectedPlugin" class="editor-stack">
                <div class="plugin-meta-bar">
                  <div class="kind-switch">
                    <button
                      type="button"
                      class="kind-pill"
                      :class="{ active: selectedPlugin.kind === 'prompt' }"
                      @click="selectedPlugin.kind = 'prompt'"
                    >
                      AI 提示詞指令
                    </button>
                    <button
                      type="button"
                      class="kind-pill"
                      :class="{ active: selectedPlugin.kind === 'snippet' }"
                      @click="selectedPlugin.kind = 'snippet'"
                    >
                      本地文字片段（零額度）
                    </button>
                  </div>

                  <label class="inline-switch" @click="selectedPlugin.enabled = !selectedPlugin.enabled">
                    <span>啟用</span>
                    <button
                      type="button"
                      class="switch sm"
                      :class="{ on: selectedPlugin.enabled }"
                      role="switch"
                      :aria-checked="selectedPlugin.enabled"
                    >
                      <span class="switch-thumb" />
                    </button>
                  </label>
                </div>

                <div class="two-col">
                  <label class="field">
                    <span>顯示名稱</span>
                    <input v-model="selectedPlugin.name" type="text" placeholder="例如：週報模板、商務英文信" />
                  </label>
                  <label class="field">
                    <span>觸發指令</span>
                    <div class="prefix-input">
                      <span class="input-prefix">/</span>
                      <input v-model="selectedPlugin.cmd" type="text" placeholder="weekly、mail、pr" />
                    </div>
                  </label>
                </div>

                <div class="two-col">
                  <label class="field">
                    <span>簡短說明</span>
                    <input v-model="selectedPlugin.description" type="text" placeholder="顯示於斜線選單右側" />
                  </label>

                  <div v-if="selectedPlugin.kind === 'prompt'" class="field">
                    <span>執行所屬分頁</span>
                    <CustomSelect
                      :model-value="selectedPlugin.presetId"
                      :options="actionPresetOptions"
                      @update:model-value="(v) => (selectedPlugin!.presetId = String(v))"
                    />
                  </div>
                  <div v-else class="field">
                    <span>執行後自動複製</span>
                    <div
                      class="toggle-row compact"
                      @click="selectedPlugin.autoCopy = !selectedPlugin.autoCopy"
                    >
                      <span class="toggle-desc">產出片段立即複製到剪貼簿</span>
                      <button
                        type="button"
                        class="switch sm"
                        :class="{ on: selectedPlugin.autoCopy }"
                        role="switch"
                        :aria-checked="selectedPlugin.autoCopy"
                      >
                        <span class="switch-thumb" />
                      </button>
                    </div>
                  </div>
                </div>

                <div class="field">
                  <div class="field-head-row">
                    <span>{{ selectedPlugin.kind === 'prompt' ? 'Prompt 內容模板' : '文字片段內容' }}</span>
                    <div class="token-helpers">
                      <button type="button" class="token-pill" @click="appendPluginToken('{{input}}')">
                        + &#123;&#123;input&#125;&#125;
                      </button>
                      <button type="button" class="token-pill" @click="appendPluginToken('{{date}}')">
                        + &#123;&#123;date&#125;&#125;
                      </button>
                      <button type="button" class="token-pill" @click="appendPluginToken('{{datetime}}')">
                        + &#123;&#123;datetime&#125;&#125;
                      </button>
                    </div>
                  </div>
                  <textarea
                    v-model="selectedPlugin.template"
                    rows="3"
                    placeholder="輸入提示詞或文字片段內容，可使用 {{input}}、{{date}}、{{datetime}} 變數..."
                  />
                </div>

                <div class="editor-footer">
                  <button
                    type="button"
                    class="delete-btn"
                    @click="deleteCustomPlugin(selectedPlugin.id)"
                  >
                    <Trash2 :size="12" />
                    <span>刪除此擴充</span>
                  </button>
                </div>
              </div>

              <!-- External Python / JSON Plugins Folder -->
              <div class="ext-plugins-box">
                <div class="ext-head">
                  <div class="ext-title-row">
                    <FileCode2 :size="13" />
                    <span>外部 Plugins 資料夾（支援 .py / .json）</span>
                  </div>
                  <div class="ext-actions">
                    <button
                      type="button"
                      class="ext-btn"
                      title="建立範例 Python Plugin (/sys 本機環境資訊)"
                      @click="handleCreateExamplePlugin"
                    >
                      <Plus :size="11" />
                      <span>範例 Plugin</span>
                    </button>
                    <button type="button" class="ext-btn" @click="handleOpenPluginsFolder">
                      <FolderOpen :size="11" />
                      <span>開啟資料夾</span>
                    </button>
                    <button type="button" class="ext-btn" @click="emit('reload-plugins')">
                      <RefreshCw :size="11" />
                      <span>重新載入</span>
                    </button>
                  </div>
                </div>

                <div v-if="pluginsDir" class="ext-path">{{ pluginsDir }}</div>

                <div v-if="externalPlugins && externalPlugins.length" class="ext-list">
                  <div
                    v-for="ext in externalPlugins"
                    :key="ext.id"
                    class="ext-row"
                    :class="{ hasError: Boolean(ext.error) }"
                  >
                    <div class="ext-row-left">
                      <span class="kw-badge">/{{ ext.cmd }}</span>
                      <span class="ext-runtime">{{ ext.runtime === 'python' ? 'Python' : 'JSON' }}</span>
                      <div class="ext-info">
                        <span class="ext-name">{{ ext.name }}</span>
                        <span class="ext-desc">{{ ext.error ? ext.error : ext.description || ext.fileName }}</span>
                      </div>
                    </div>
                    <button
                      v-if="!ext.error"
                      type="button"
                      class="switch sm"
                      :class="{ on: isToolEnabled(ext.id) }"
                      role="switch"
                      :aria-checked="isToolEnabled(ext.id)"
                      @click="toggleLocalTool(ext.id)"
                    >
                      <span class="switch-thumb" />
                    </button>
                  </div>
                </div>
                <div v-else class="ext-empty">
                  尚無外部外掛。點擊上方「範例 Plugin」可立即建立示範用的 <code>/sys</code> Python 外掛，或將自寫的 <code>.py</code> / <code>.json</code> 放入資料夾後按「重新載入」。
                </div>
              </div>
            </div>
          </div>

          <!-- SECTION 3: Selection Actions -->
          <div v-else-if="activeTab === 'selection'" class="pane-body">
            <!-- Visual Trigger Mode Cards -->
            <div class="mode-grid">
              <button
                type="button"
                class="mode-card"
                :class="{ active: draft.selectionActionMode === 'tooltip' }"
                @click="draft.selectionActionMode = 'tooltip'"
              >
                <div class="mode-head">
                  <MousePointerClick :size="14" class="mode-icon" />
                  <span class="mode-title">浮動工具列</span>
                  <span class="rec-tag">推薦</span>
                </div>
                <p>在文字框 / 游標旁直接彈出迷你動作列，不遮擋原畫面</p>
              </button>

              <button
                type="button"
                class="mode-card"
                :class="{ active: draft.selectionActionMode === 'menu' }"
                @click="draft.selectionActionMode = 'menu'"
              >
                <div class="mode-head">
                  <PanelTop :size="14" class="mode-icon" />
                  <span class="mode-title">視窗內動作列</span>
                </div>
                <p>喚出主視窗並在上方顯示反白預覽與 1–9 快速動作鈕</p>
              </button>

              <button
                type="button"
                class="mode-card"
                :class="{ active: draft.selectionActionMode === 'direct-translate' }"
                @click="draft.selectionActionMode = 'direct-translate'"
              >
                <div class="mode-head">
                  <MessageSquare :size="14" class="mode-icon" />
                  <span class="mode-title">直接自動翻譯</span>
                </div>
                <p>不挑選動作，反白按熱鍵直接送入翻譯分頁</p>
              </button>
            </div>

            <div
              ref="actionBarEl"
              class="chip-bar action-bar"
              :class="{ sorting: chipSort?.active }"
              @click.capture="onChipClickCapture"
            >
              <TransitionGroup name="chip-move">
                <div
                  v-for="(act, idx) in draft.selectionActions"
                  :key="act.id"
                  :ref="(el) => setChipEl(act.id, el)"
                  class="chip-wrap"
                  :class="{ placeholder: chipSort?.active && chipSort.id === act.id }"
                  title="拖曳或 Alt+←/→ 調整順序（對應快捷數字鍵）"
                  @pointerdown="onChipPointerDown($event, act.id)"
                >
                  <button
                    type="button"
                    class="entity-chip draggable"
                    :class="{ active: act.id === selectedActionId }"
                    @click="selectedActionId = act.id"
                    @keydown.alt.left.prevent="moveSelectionAction(act.id, -1)"
                    @keydown.alt.right.prevent="moveSelectionAction(act.id, 1)"
                  >
                    <span class="act-idx">{{ idx + 1 }}</span>
                    <span>{{ act.name || '未命名' }}</span>
                  </button>
                  <button
                    v-if="draft.selectionActions.length > 1"
                    type="button"
                    class="chip-remove"
                    :title="`刪除「${act.name || '未命名'}」`"
                    :aria-label="`刪除「${act.name || '未命名'}」`"
                    @click.stop="deleteSelectionAction(act.id)"
                  >
                    <X :size="10" />
                  </button>
                </div>
              </TransitionGroup>
              <div
                v-if="chipSort?.active && sortingAction"
                class="chip-ghost"
                :class="{ settling: chipSort.settling }"
                :style="{ transform: `translate(${chipSort.x}px, ${chipSort.y}px)`, width: `${chipSort.w}px` }"
                aria-hidden="true"
              >
                <span class="entity-chip draggable active">
                  <span class="act-idx">{{ sortingActionIndex + 1 }}</span>
                  <span>{{ sortingAction.name || '未命名' }}</span>
                </span>
              </div>
              <button type="button" class="entity-chip add" @click="addSelectionAction">
                <Plus :size="12" />
                <span>新增動作</span>
              </button>
              <span class="chip-hint">拖曳標籤可排序</span>
            </div>

            <div v-if="selectedAction" class="editor-stack">
              <div class="two-col">
                <label class="field">
                  <span>動作名稱（顯示於浮動工具列）</span>
                  <input v-model="selectedAction.name" type="text" placeholder="例如：中文潤飾" />
                </label>
                <div class="field">
                  <span>浮動工具列執行方式</span>
                  <div class="kind-switch full">
                    <button
                      type="button"
                      class="kind-pill"
                      :class="{ active: (selectedAction.outputMode || 'replace') === 'replace' }"
                      @click="selectedAction.outputMode = 'replace'"
                    >
                      直接替換當前文字
                    </button>
                    <button
                      type="button"
                      class="kind-pill"
                      :class="{ active: selectedAction.outputMode === 'chat' }"
                      @click="selectedAction.outputMode = 'chat'"
                    >
                      在主視窗顯示
                    </button>
                  </div>
                </div>
              </div>

              <div v-if="selectedAction.outputMode === 'chat'" class="field">
                <span>執行所屬分頁</span>
                <CustomSelect
                  :model-value="selectedAction.presetId"
                  :options="actionPresetOptions"
                  @update:model-value="(v) => (selectedAction!.presetId = String(v))"
                />
              </div>

              <label class="field">
                <span>動作指令 Prompt（留空＝沿用所選分頁的預設規則）</span>
                <textarea
                  v-model="selectedAction.prompt"
                  rows="4"
                  placeholder="告訴 AI 要如何處理反白選取的文字..."
                />
              </label>

            </div>
          </div>

          <!-- SECTION 4: Appearance & Zoom -->
          <div v-else-if="activeTab === 'appearance'" class="pane-body appearance-body">
            <div class="zoom-card">
              <div class="zoom-card-head">
                <div class="skin-section-head">
                  <ZoomIn :size="13" />
                  <span>介面縮放</span>
                  <span class="skin-count">{{ draft.uiZoom }}%</span>
                </div>
                <button
                  v-if="draft.uiZoom !== 100"
                  type="button"
                  class="zoom-reset-link"
                  @click="updateDraftZoom(100)"
                >
                  <RotateCcw :size="11" />
                  <span>重設 100%</span>
                </button>
              </div>

              <div class="zoom-slider-row">
                <span class="zoom-bound">70%</span>
                <input
                  type="range"
                  class="zoom-slider"
                  min="70"
                  max="150"
                  step="5"
                  :value="draft.uiZoom"
                  @input="onZoomSliderInput"
                  @change="onZoomSliderCommit"
                />
                <span class="zoom-bound">150%</span>
              </div>

              <div class="zoom-presets">
                <button
                  v-for="pct in zoomPresets"
                  :key="pct"
                  type="button"
                  class="zoom-preset-btn"
                  :class="{ active: draft.uiZoom === pct }"
                  @click="updateDraftZoom(pct)"
                >
                  {{ pct }}%
                </button>
              </div>

              <div class="zoom-toggle-row" @click="toggleScaleWindowWithZoom">
                <div>
                  <div class="toggle-title">視窗隨縮放等比調整尺寸</div>
                  <div class="toggle-desc">
                    縮放時以視窗中心等比調整大小，並自動限制在目前螢幕工作區內
                  </div>
                </div>
                <button
                  type="button"
                  class="switch"
                  :class="{ on: draft.scaleWindowWithZoom }"
                  role="switch"
                  :aria-checked="draft.scaleWindowWithZoom"
                >
                  <span class="switch-thumb" />
                </button>
              </div>
            </div>

            <div class="skin-section">
              <div class="skin-section-head">
                <Moon :size="13" />
                <span>暗色系</span>
                <span class="skin-count">{{ darkSkins.length }}</span>
              </div>
              <div class="skin-grid">
                <button
                  v-for="skin in darkSkins"
                  :key="skin.id"
                  type="button"
                  class="skin-card"
                  :class="{ selected: draft.theme === skin.id }"
                  @click="pickTheme(skin.id)"
                >
                  <div class="skin-preview" :style="{ background: skin.previewBg }">
                    <div
                      class="skin-preview-glow"
                      :style="{
                        background: `radial-gradient(circle at 25% 20%, ${skin.previewAccent}55, transparent 60%), radial-gradient(circle at 80% 20%, ${skin.previewAccent2}44, transparent 60%)`,
                      }"
                    />
                    <div class="skin-preview-bar">
                      <span class="sp-dot" :style="{ background: skin.previewAccent }" />
                      <span class="sp-dot" :style="{ background: skin.previewAccent2 }" />
                    </div>
                    <div class="skin-preview-line" style="background: rgba(255,255,255,0.18)" />
                    <div class="skin-preview-line short" :style="{ background: skin.previewAccent + '90' }" />
                  </div>
                  <div class="skin-meta">
                    <div class="skin-name-row">
                      <span class="skin-name">{{ skin.name }}</span>
                      <Check v-if="draft.theme === skin.id" :size="13" class="skin-check" />
                    </div>
                    <span class="skin-sub">{{ skin.subtitle }}</span>
                  </div>
                </button>
              </div>
            </div>

            <div class="skin-section">
              <div class="skin-section-head">
                <Sun :size="13" />
                <span>亮色系</span>
                <span class="skin-count">{{ lightSkins.length }}</span>
              </div>
              <div class="skin-grid">
                <button
                  v-for="skin in lightSkins"
                  :key="skin.id"
                  type="button"
                  class="skin-card"
                  :class="{ selected: draft.theme === skin.id }"
                  @click="pickTheme(skin.id)"
                >
                  <div class="skin-preview" :style="{ background: skin.previewBg }">
                    <div
                      class="skin-preview-glow"
                      :style="{
                        background: `radial-gradient(circle at 25% 20%, ${skin.previewAccent}44, transparent 62%), radial-gradient(circle at 80% 20%, ${skin.previewAccent2}44, transparent 62%)`,
                      }"
                    />
                    <div class="skin-preview-bar">
                      <span class="sp-dot" :style="{ background: skin.previewAccent }" />
                      <span class="sp-dot" :style="{ background: skin.previewAccent2 }" />
                    </div>
                    <div class="skin-preview-line" style="background: rgba(0,0,0,0.12)" />
                    <div class="skin-preview-line short" :style="{ background: skin.previewAccent + '90' }" />
                  </div>
                  <div class="skin-meta">
                    <div class="skin-name-row">
                      <span class="skin-name">{{ skin.name }}</span>
                      <Check v-if="draft.theme === skin.id" :size="13" class="skin-check" />
                    </div>
                    <span class="skin-sub">{{ skin.subtitle }}</span>
                  </div>
                </button>
              </div>
            </div>
          </div>

          <!-- SECTION 5: General & Performance -->
          <div v-else class="pane-body general-layout">
            <div class="settings-group">
              <div class="group-label">全域快捷鍵</div>
              <div class="two-col">
                <div class="field">
                  <span class="label-inline">
                    <Keyboard :size="12" />
                    喚出 / 隱藏視窗
                  </span>
                  <HotkeyRecorder v-model="draft.hotkey" />
                  <small v-if="hotkeyError" class="hint-error">{{ hotkeyError }}</small>
                </div>
                <div class="field">
                  <span class="label-inline">
                    <Keyboard :size="12" />
                    反白文字快選動作
                  </span>
                  <HotkeyRecorder v-model="draft.translateHotkey" :allow-empty="true" />
                  <small v-if="translateHotkeyError" class="hint-error">{{ translateHotkeyError }}</small>
                </div>
              </div>
            </div>

            <div class="settings-group">
              <div class="group-label">視窗與操作行為</div>
              <div class="toggle-list">
                <div class="toggle-row" @click="draft.alwaysOnTop = !draft.alwaysOnTop">
                  <div>
                    <div class="toggle-title">視窗永遠置頂</div>
                    <div class="toggle-desc">懸浮於最上層，方便對照翻譯或文件</div>
                  </div>
                  <button type="button" class="switch" :class="{ on: draft.alwaysOnTop }" role="switch" :aria-checked="draft.alwaysOnTop">
                    <span class="switch-thumb" />
                  </button>
                </div>

                <div class="toggle-row" @click="draft.hideOnBlur = !draft.hideOnBlur">
                  <div>
                    <div class="toggle-title">未置頂時點視窗外自動收起</div>
                    <div class="toggle-desc">切回工作視窗即自動隱藏（回覆串流中會自動保護不誤收）</div>
                  </div>
                  <button type="button" class="switch" :class="{ on: draft.hideOnBlur }" role="switch" :aria-checked="draft.hideOnBlur">
                    <span class="switch-thumb" />
                  </button>
                </div>

                <div class="toggle-row" @click="draft.autoSpeakWord = !draft.autoSpeakWord">
                  <div>
                    <div class="toggle-title">單字翻譯自動發音</div>
                    <div class="toggle-desc">查單字 / 短片語時自動朗讀第一個譯詞</div>
                  </div>
                  <button type="button" class="switch" :class="{ on: draft.autoSpeakWord }" role="switch" :aria-checked="draft.autoSpeakWord">
                    <span class="switch-thumb" />
                  </button>
                </div>

                <div class="toggle-row" @click="draft.hideAfterCopy = !draft.hideAfterCopy">
                  <div>
                    <div class="toggle-title">快捷複製後自動隱藏視窗</div>
                    <div class="toggle-desc">按 Ctrl + Shift + C 複製後自動收起</div>
                  </div>
                  <button type="button" class="switch" :class="{ on: draft.hideAfterCopy }" role="switch" :aria-checked="draft.hideAfterCopy">
                    <span class="switch-thumb" />
                  </button>
                </div>

                <div class="toggle-row" @click="draft.launchAtLogin = !draft.launchAtLogin">
                  <div>
                    <div class="toggle-title">Windows 開機自動啟動</div>
                    <div class="toggle-desc">開機即常駐背景，隨時可按熱鍵喚出</div>
                  </div>
                  <button type="button" class="switch" :class="{ on: draft.launchAtLogin }" role="switch" :aria-checked="draft.launchAtLogin">
                    <span class="switch-thumb" />
                  </button>
                </div>
              </div>
            </div>

            <div class="settings-group">
              <div class="group-label">AI 模型與預熱效能</div>
              <div class="two-col">
                <div class="field">
                  <span>預設模型（Antigravity 額度）</span>
                  <CustomSelect
                    :model-value="draft.defaultModel"
                    :options="defaultModelOptions"
                    @update:model-value="(v) => (draft.defaultModel = String(v))"
                  />
                </div>
                <div class="field">
                  <span>閒置自動回收背景 agy</span>
                  <CustomSelect
                    :model-value="draft.idleReclaimMinutes"
                    :options="idleOptions"
                    @update:model-value="(v) => (draft.idleReclaimMinutes = Number(v))"
                  />
                </div>
              </div>

              <div class="toggle-list">
                <div class="toggle-row" @click="draft.prewarmEnabled = !draft.prewarmEnabled">
                  <div>
                    <div class="toggle-title">背景預熱啟動（零額外額度消耗）</div>
                    <div class="toggle-desc">喚出視窗或切換分頁時先在背景啟動 agy，縮短冷啟動等待</div>
                  </div>
                  <button type="button" class="switch" :class="{ on: draft.prewarmEnabled }" role="switch" :aria-checked="draft.prewarmEnabled">
                    <span class="switch-thumb" />
                  </button>
                </div>

                <div class="toggle-row" @click="draft.autoCleanConversations = !draft.autoCleanConversations">
                  <div>
                    <div class="toggle-title">清空或結束時自動刪除暫存紀錄</div>
                    <div class="toggle-desc">自動清理背景 agy CLI 暫存對話</div>
                  </div>
                  <button type="button" class="switch" :class="{ on: draft.autoCleanConversations }" role="switch" :aria-checked="draft.autoCleanConversations">
                    <span class="switch-thumb" />
                  </button>
                </div>
              </div>

              <label class="field api-box">
                <span class="label-inline">
                  <Zap :size="12" />
                  Gemini API Key（選填：直連極速串流）
                </span>
                <input
                  v-model="draft.geminiApiKey"
                  type="password"
                  placeholder="留空＝自動沿用 Antigravity 帳號額度"
                />
              </label>
            </div>
          </div>

          <footer class="modal-footer">
            <span v-if="hasChanges" class="dirty-hint">
              <span class="dirty-dot" />
              <span>尚有未儲存變更</span>
            </span>
            <span v-else />
            <div class="footer-btns">
              <button type="button" class="btn-secondary" @click="emit('close')">取消</button>
              <button type="button" class="btn-primary" @click="handleSave">
                <Check :size="13" />
                <span>儲存套用</span>
              </button>
            </div>
          </footer>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.modal-backdrop {
  position: fixed;
  inset: 0;
  background: rgba(0, 0, 0, 0.56);
  backdrop-filter: blur(6px);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 60;
  padding: 14px;
}

.modal-card {
  width: 100%;
  max-width: 720px;
  height: 540px;
  max-height: 100%;
  background: var(--bg-surface);
  border: 1px solid var(--border-strong);
  border-radius: 14px;
  box-shadow: var(--shadow-modal);
  overflow: hidden;
  display: flex;
}

.modal-shell {
  display: flex;
  width: 100%;
  height: 100%;
  min-height: 0;
}

/* Left Navigation Rail */
.nav-rail {
  width: 152px;
  flex-shrink: 0;
  background: var(--bg-root);
  border-right: 1px solid var(--border-subtle);
  padding: 14px 10px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.nav-brand {
  font-family: var(--font-display);
  font-size: 14px;
  font-weight: 700;
  color: var(--text-primary);
  padding: 0 8px 4px;
  letter-spacing: 0.01em;
}

.nav-list {
  display: flex;
  flex-direction: column;
  gap: 3px;
}

.nav-item {
  width: 100%;
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 10px;
  border-radius: 8px;
  border: 1px solid transparent;
  background: transparent;
  color: var(--text-secondary);
  font-size: 12.5px;
  font-weight: 500;
  text-align: left;
  white-space: nowrap;
  cursor: pointer;
  transition: all 0.14s ease;
}

.nav-item svg {
  flex-shrink: 0;
}

.nav-item:hover {
  background: var(--bg-hover);
  color: var(--text-primary);
}

.nav-item.active {
  background: var(--bg-surface);
  border-color: var(--border-subtle);
  box-shadow: var(--specular);
  color: var(--skin-accent);
  font-weight: 600;
}

.nav-count {
  margin-left: auto;
  font-family: var(--font-mono);
  font-size: 10px;
  padding: 1px 5px;
  border-radius: 999px;
  background: var(--bg-elevated);
  color: var(--text-muted);
}

/* Right Content Pane */
.content-pane {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
}

.pane-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  padding: 13px 16px 11px;
  border-bottom: 1px solid var(--border-subtle);
  flex-shrink: 0;
}

.pane-heading h2 {
  font-family: var(--font-display);
  font-size: 14.5px;
  font-weight: 600;
  color: var(--text-primary);
  line-height: 1.3;
}

.pane-heading p {
  font-size: 11.5px;
  color: var(--text-muted);
  margin-top: 2px;
  line-height: 1.4;
}

.icon-close {
  background: transparent;
  border: none;
  color: var(--text-muted);
  width: 26px;
  height: 26px;
  border-radius: 7px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  flex-shrink: 0;
}

.icon-close:hover {
  background: var(--bg-hover);
  color: var(--text-primary);
}

.pane-body {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: 14px 16px 18px;
  display: flex;
  flex-direction: column;
  gap: 13px;
}

/* Horizontal Entity Selector Strip */
.chip-bar {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
  padding-bottom: 10px;
  border-bottom: 1px solid var(--border-subtle);
}

.entity-chip {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 28px;
  padding: 0 10px 0 7px;
  border-radius: 8px;
  border: 1px solid var(--border-subtle);
  background: var(--bg-elevated);
  color: var(--text-secondary);
  font-size: 12px;
  font-weight: 500;
  white-space: nowrap;
  flex-shrink: 0;
  cursor: pointer;
  transition: all 0.13s ease;
}

.entity-chip:hover {
  border-color: var(--border-strong);
  color: var(--text-primary);
}

.entity-chip.active {
  background: var(--skin-accent-soft);
  border-color: var(--skin-accent);
  color: var(--text-primary);
  font-weight: 600;
}

.entity-chip.add {
  border-style: dashed;
  background: transparent;
  padding: 0 9px;
}

.entity-chip.add:hover {
  background: var(--bg-hover);
}

.tpl-anchor {
  position: relative;
}

.tpl-trigger {
  padding: 0 9px;
  background: transparent;
}

.tpl-dropdown {
  position: absolute;
  top: calc(100% + 5px);
  right: 0;
  width: 224px;
  max-height: 260px;
  overflow-y: auto;
  padding: 5px;
  border-radius: 10px;
  background: var(--bg-popover);
  border: 1px solid var(--border-strong);
  box-shadow: var(--shadow-popover);
  z-index: 30;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.tpl-head {
  font-size: 10.5px;
  color: var(--text-muted);
  padding: 4px 7px 5px;
}

.tpl-item {
  width: 100%;
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 6px 7px;
  border-radius: 6px;
  border: none;
  background: transparent;
  color: var(--text-secondary);
  font-size: 12px;
  text-align: left;
  cursor: pointer;
}

.tpl-item:hover {
  background: var(--bg-hover);
  color: var(--text-primary);
}

.tpl-name {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.mini-badge {
  width: 18px;
  height: 18px;
  border-radius: 5px;
  border: 1px solid transparent;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.kw-badge {
  font-family: var(--font-mono);
  font-size: 10.5px;
  font-weight: 600;
  padding: 1px 5px;
  border-radius: 4px;
  background: var(--skin-accent-soft);
  color: var(--skin-accent);
  flex-shrink: 0;
}

.act-idx {
  width: 17px;
  height: 17px;
  border-radius: 4px;
  background: var(--bg-kbd);
  border: 1px solid var(--border-subtle);
  font-family: var(--font-mono);
  font-size: 10px;
  font-weight: 600;
  color: var(--skin-accent);
  display: inline-flex;
  align-items: center;
  justify-content: center;
}

/* Editor Form */
.editor-stack {
  display: flex;
  flex-direction: column;
  gap: 11px;
}

.two-col {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 10px;
}

.field {
  display: flex;
  flex-direction: column;
  gap: 5px;
}

.field > span,
.field-head-row > span {
  font-size: 11.5px;
  font-weight: 600;
  color: var(--text-secondary);
}

.field-head-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 6px 8px;
}

.token-helpers {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  flex-shrink: 0;
}

.token-pill {
  padding: 2px 7px;
  border-radius: 5px;
  border: 1px solid var(--border-subtle);
  background: var(--bg-elevated);
  color: var(--skin-accent);
  font-family: var(--font-mono);
  font-size: 10.5px;
  white-space: nowrap;
  flex-shrink: 0;
  cursor: pointer;
  transition: all 0.12s ease;
}

.token-pill:hover {
  border-color: var(--skin-accent);
  background: var(--skin-accent-soft);
}

.label-inline {
  display: inline-flex;
  align-items: center;
  gap: 5px;
}

.field input[type='text'],
.field input[type='password'],
.field textarea {
  width: 100%;
  background: var(--bg-elevated);
  border: 1px solid var(--border-subtle);
  border-radius: 8px;
  padding: 7px 10px;
  font-size: 12.5px;
  color: var(--text-primary);
  outline: none;
  transition: border-color 0.14s ease;
}

.field input:focus,
.field textarea:focus {
  border-color: var(--skin-composer-focus);
}

.field textarea {
  resize: vertical;
  line-height: 1.5;
}

.prefix-input {
  display: flex;
  align-items: center;
  background: var(--bg-elevated);
  border: 1px solid var(--border-subtle);
  border-radius: 8px;
  overflow: hidden;
  transition: border-color 0.14s ease;
}

.prefix-input:focus-within {
  border-color: var(--skin-composer-focus);
}

.input-prefix {
  padding: 0 9px;
  height: 100%;
  display: inline-flex;
  align-items: center;
  background: var(--bg-root);
  border-right: 1px solid var(--border-subtle);
  font-family: var(--font-mono);
  font-size: 13px;
  font-weight: 700;
  color: var(--skin-accent);
}

.prefix-input input {
  border: none !important;
  border-radius: 0 !important;
  background: transparent !important;
}

/* Interactive URL Preview */
.preview-card {
  padding: 9px 11px;
  border-radius: 9px;
  background: var(--bg-code);
  border: 1px solid var(--border-subtle);
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.preview-top {
  display: flex;
  align-items: center;
  gap: 8px;
}

.preview-cmd-label {
  font-size: 11px;
  color: var(--text-muted);
  white-space: nowrap;
}

.preview-cmd-label code {
  font-family: var(--font-mono);
  color: var(--skin-accent);
  font-weight: 600;
}

.preview-test-input {
  flex: 1;
  min-width: 80px;
  height: 24px;
  padding: 0 8px;
  border-radius: 6px;
  border: 1px solid var(--border-subtle);
  background: var(--bg-surface);
  color: var(--text-primary);
  font-size: 11.5px;
  outline: none;
}

.preview-test-input:focus {
  border-color: var(--skin-composer-focus);
}

.preview-open-btn {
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
  cursor: pointer;
  white-space: nowrap;
}

.preview-open-btn:hover {
  border-color: var(--skin-accent);
  color: var(--skin-accent);
  background: var(--skin-accent-soft);
}

.preview-url {
  font-family: var(--font-mono);
  font-size: 11.5px;
  color: var(--text-secondary);
  word-break: break-all;
}

/* Collapsible Advanced Box */
.adv-box {
  border-radius: 9px;
  border: 1px solid var(--border-subtle);
  background: var(--bg-elevated);
  overflow: hidden;
}

.adv-toggle {
  width: 100%;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 8px 11px;
  border: none;
  background: transparent;
  color: var(--text-secondary);
  font-size: 11.5px;
  font-weight: 600;
  cursor: pointer;
}

.adv-toggle:hover {
  color: var(--text-primary);
}

.adv-toggle svg {
  transition: transform 0.16s ease;
}

.adv-toggle svg.rotated {
  transform: rotate(180deg);
}

.adv-body {
  padding: 0 11px 11px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

/* Mode Selector Cards */
.mode-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 8px;
}

.mode-card {
  display: flex;
  flex-direction: column;
  justify-content: flex-start;
  gap: 5px;
  padding: 10px 11px;
  border-radius: 9px;
  border: 1px solid var(--border-subtle);
  background: var(--bg-elevated);
  text-align: left;
  cursor: pointer;
  transition: all 0.14s ease;
}

.mode-card:hover {
  border-color: var(--border-strong);
}

.mode-card.active {
  border-color: var(--skin-accent);
  background: var(--skin-accent-soft);
  box-shadow: var(--specular);
}

.mode-head {
  display: flex;
  align-items: center;
  gap: 5px;
  min-width: 0;
  font-size: 12px;
  font-weight: 600;
  color: var(--text-primary);
}

.mode-icon {
  flex-shrink: 0;
}

.mode-title {
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.mode-card.active .mode-head {
  color: var(--skin-accent);
}

.rec-tag {
  margin-left: auto;
  font-size: 10px;
  line-height: 1.2;
  padding: 2px 6px;
  border-radius: 999px;
  background: var(--skin-accent);
  color: var(--skin-accent-fg);
  font-weight: 700;
  white-space: nowrap;
  flex-shrink: 0;
}

.mode-card p {
  font-size: 11px;
  color: var(--text-secondary);
  line-height: 1.45;
}

/* Icons & Swatches */
.icon-grid {
  display: grid;
  grid-template-columns: repeat(8, 1fr);
  gap: 5px;
}

.icon-choice {
  height: 29px;
  border-radius: 7px;
  border: 1px solid var(--border-subtle);
  background: var(--bg-elevated);
  color: var(--text-secondary);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
}

.icon-choice:hover {
  background: var(--bg-active);
  color: var(--text-primary);
}

.swatch-row {
  display: flex;
  align-items: center;
  gap: 7px;
  padding-top: 6px;
}

.swatch {
  width: 18px;
  height: 18px;
  border-radius: 50%;
  border: 2px solid transparent;
  cursor: pointer;
  transition: transform 0.12s ease;
}

.swatch.selected {
  border-color: var(--text-primary);
  transform: scale(1.16);
}

.editor-footer {
  display: flex;
  justify-content: flex-end;
  align-items: center;
  gap: 8px;
  padding-top: 2px;
}

/* Draggable selection-action chips */
.action-bar {
  position: relative;
}

.action-bar.sorting,
.action-bar.sorting .entity-chip {
  cursor: grabbing;
  user-select: none;
}

.chip-wrap {
  position: relative;
  display: inline-flex;
  flex-shrink: 0;
  border-radius: 8px;
  touch-action: none;
}

/* Others slide aside while sorting (FLIP move transition). */
.chip-move-move {
  transition: transform 0.2s cubic-bezier(0.2, 0.8, 0.2, 1);
}

/* Landing slot left behind by the lifted chip. */
.chip-wrap.placeholder > * {
  visibility: hidden;
}

.chip-wrap.placeholder::after {
  content: '';
  position: absolute;
  inset: 0;
  border-radius: 8px;
  border: 1px dashed var(--skin-accent);
  background: var(--skin-accent-soft);
}

.chip-ghost {
  position: absolute;
  top: 0;
  left: 0;
  z-index: 5;
  display: inline-flex;
  pointer-events: none;
  will-change: transform;
}

.chip-ghost .entity-chip {
  width: 100%;
  /* Opaque lift: accent tint layered over the elevated surface so chips beneath
     never show through the translucent active background. */
  background: linear-gradient(var(--skin-accent-soft), var(--skin-accent-soft)), var(--bg-elevated);
  box-shadow: var(--shadow-popover);
  transform: scale(1.06);
  transition: transform 0.16s ease, box-shadow 0.16s ease;
}

.chip-ghost.settling {
  transition: transform 0.16s cubic-bezier(0.2, 0.8, 0.2, 1);
}

.chip-ghost.settling .entity-chip {
  transform: scale(1);
  box-shadow: none;
}

.entity-chip.draggable {
  cursor: grab;
}

.action-bar.sorting .chip-remove {
  display: none;
}

@media (prefers-reduced-motion: reduce) {
  .chip-move-move,
  .chip-ghost.settling,
  .chip-ghost .entity-chip {
    transition: none;
  }
}

.chip-remove {
  position: absolute;
  top: -6px;
  right: -6px;
  width: 16px;
  height: 16px;
  border-radius: 50%;
  border: 1px solid var(--border-strong);
  background: var(--bg-elevated);
  color: var(--text-muted);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  padding: 0;
  cursor: pointer;
  opacity: 0;
  transform: scale(0.85);
  transition: opacity 0.12s ease, transform 0.12s ease, color 0.12s ease;
}

.chip-wrap:hover .chip-remove,
.chip-remove:focus-visible {
  opacity: 1;
  transform: scale(1);
}

.chip-remove:hover {
  color: var(--danger);
  border-color: var(--danger);
  background: var(--danger-soft);
}

.chip-hint {
  margin-left: auto;
  font-size: 11px;
  color: var(--text-muted);
  white-space: nowrap;
  flex-shrink: 0;
}

.delete-btn {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 5px 10px;
  border-radius: 7px;
  border: 1px solid rgba(248, 113, 113, 0.35);
  background: var(--danger-soft);
  color: var(--danger);
  font-size: 11.5px;
  cursor: pointer;
}

.empty-editor {
  padding: 36px 12px;
  text-align: center;
  font-size: 12.5px;
  color: var(--text-muted);
}

/* Appearance & Zoom */
.appearance-body {
  gap: 15px;
}

.zoom-card {
  display: flex;
  flex-direction: column;
  gap: 10px;
  padding: 11px 12px;
  border-radius: 10px;
  background: var(--bg-elevated);
  border: 1px solid var(--border-subtle);
}

.zoom-card-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.zoom-reset-link {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 2px 7px;
  border-radius: 6px;
  border: 1px solid var(--border-subtle);
  background: var(--bg-surface);
  color: var(--text-secondary);
  font-size: 11px;
  cursor: pointer;
}

.zoom-slider-row {
  display: flex;
  align-items: center;
  gap: 10px;
}

.zoom-bound {
  font-family: var(--font-mono);
  font-size: 10.5px;
  color: var(--text-muted);
}

.zoom-slider {
  flex: 1;
  accent-color: var(--skin-accent);
  cursor: pointer;
  outline: none;
}

.zoom-slider:focus-visible {
  outline: none;
  filter: drop-shadow(0 0 4px var(--skin-composer-focus));
}

/* Slash Tools & Plugins UI */
.subtab-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 8px;
}

.subtab-pills {
  display: inline-flex;
  gap: 3px;
  padding: 3px;
  border-radius: 8px;
  background: var(--bg-root);
  border: 1px solid var(--border-subtle);
}

.subtab-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 4px 10px;
  border-radius: 6px;
  border: 1px solid transparent;
  background: transparent;
  color: var(--text-secondary);
  font-size: 12px;
  font-weight: 500;
  white-space: nowrap;
  flex-shrink: 0;
  cursor: pointer;
  transition: all 0.13s ease;
}

.subtab-btn:hover {
  color: var(--text-primary);
}

.subtab-btn.active {
  background: var(--bg-surface);
  border-color: var(--border-subtle);
  color: var(--skin-accent);
  font-weight: 600;
}

.subtab-count {
  font-family: var(--font-mono);
  font-size: 10px;
  padding: 1px 5px;
  border-radius: 999px;
  background: var(--bg-elevated);
  color: var(--text-muted);
  white-space: nowrap;
  flex-shrink: 0;
}

.bulk-btns {
  display: inline-flex;
  align-items: center;
  gap: 5px;
}

.tools-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 7px;
}

.tool-switch-card {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 8px 10px;
  border-radius: 9px;
  background: var(--bg-elevated);
  border: 1px solid var(--border-subtle);
  cursor: pointer;
  transition: opacity 0.14s ease, border-color 0.14s ease;
}

.tool-switch-card:hover {
  border-color: var(--border-strong);
}

.tool-switch-card.disabled {
  opacity: 0.55;
}

.tool-sw-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.tool-sw-desc {
  font-size: 11px;
  color: var(--text-secondary);
  line-height: 1.4;
}

.plugins-section {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.entity-chip.muted {
  opacity: 0.55;
}

.plugin-meta-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  flex-wrap: wrap;
}

.kind-switch {
  display: inline-flex;
  gap: 3px;
  padding: 2px;
  border-radius: 7px;
  background: var(--bg-root);
  border: 1px solid var(--border-subtle);
}

.kind-switch.full {
  display: grid;
  grid-template-columns: 1fr 1fr;
  height: 34px;
  align-items: stretch;
}

.kind-pill {
  padding: 4px 9px;
  border-radius: 5px;
  border: none;
  background: transparent;
  color: var(--text-secondary);
  font-size: 11.5px;
  font-weight: 500;
  white-space: nowrap;
  flex-shrink: 0;
  cursor: pointer;
}

.kind-pill.active {
  background: var(--skin-accent-soft);
  color: var(--skin-accent);
  font-weight: 600;
}

.inline-switch {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 11.5px;
  font-weight: 600;
  color: var(--text-secondary);
  cursor: pointer;
}

.toggle-row.compact {
  padding: 6px 10px;
}

.switch.sm {
  width: 30px;
  height: 17px;
}

.switch.sm .switch-thumb {
  width: 11px;
  height: 11px;
}

.switch.sm.on .switch-thumb {
  transform: translateX(13px);
}

.ext-plugins-box {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 10px 12px;
  border-radius: 10px;
  background: var(--bg-elevated);
  border: 1px solid var(--border-subtle);
}

.ext-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 8px;
}

.ext-title-row {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  font-weight: 600;
  color: var(--text-primary);
}

.ext-actions {
  display: inline-flex;
  align-items: center;
  gap: 5px;
}

.ext-btn {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  height: 24px;
  padding: 0 8px;
  border-radius: 6px;
  border: 1px solid var(--border-subtle);
  background: var(--bg-surface);
  color: var(--text-secondary);
  font-size: 11px;
  font-weight: 500;
  white-space: nowrap;
  flex-shrink: 0;
  cursor: pointer;
}

.ext-btn:hover {
  border-color: var(--skin-accent);
  color: var(--skin-accent);
  background: var(--skin-accent-soft);
}

.ext-path {
  font-family: var(--font-mono);
  font-size: 10.5px;
  color: var(--text-muted);
  word-break: break-all;
}

.ext-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.ext-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 7px 9px;
  border-radius: 8px;
  background: var(--bg-surface);
  border: 1px solid var(--border-subtle);
}

.ext-row.hasError {
  border-color: rgba(248, 113, 113, 0.45);
}

.ext-row-left {
  display: flex;
  align-items: center;
  gap: 7px;
  min-width: 0;
}

.ext-runtime {
  font-family: var(--font-mono);
  font-size: 10px;
  font-weight: 600;
  padding: 1px 6px;
  border-radius: 999px;
  background: var(--bg-elevated);
  color: var(--text-secondary);
  white-space: nowrap;
  flex-shrink: 0;
}

.ext-info {
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.ext-name {
  font-size: 12px;
  font-weight: 600;
  color: var(--text-primary);
}

.ext-desc {
  font-size: 11px;
  color: var(--text-muted);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.ext-row.hasError .ext-desc {
  color: var(--danger);
}

.ext-empty {
  font-size: 11.5px;
  color: var(--text-muted);
  line-height: 1.5;
}

.ext-empty code {
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--skin-accent);
}

.zoom-presets {
  display: flex;
  gap: 6px;
  flex-wrap: wrap;
}

.zoom-preset-btn {
  padding: 4px 10px;
  border-radius: 7px;
  border: 1px solid var(--border-subtle);
  background: var(--bg-surface);
  color: var(--text-secondary);
  font-family: var(--font-mono);
  font-size: 11.5px;
  cursor: pointer;
}

.zoom-preset-btn.active {
  background: var(--skin-accent-soft);
  border-color: var(--skin-accent);
  color: var(--skin-accent);
  font-weight: 600;
}

.zoom-toggle-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding-top: 9px;
  border-top: 1px solid var(--border-subtle);
  cursor: pointer;
}

.skin-section {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.skin-section-head {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  font-weight: 600;
  color: var(--text-secondary);
}

.skin-count {
  font-family: var(--font-mono);
  font-size: 10.5px;
  padding: 1px 6px;
  border-radius: 999px;
  background: var(--bg-elevated);
  color: var(--text-muted);
}

.skin-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 8px;
}

.skin-card {
  display: flex;
  flex-direction: column;
  text-align: left;
  border-radius: 10px;
  border: 1px solid var(--border-subtle);
  background: var(--bg-elevated);
  overflow: hidden;
  cursor: pointer;
  transition: all 0.14s ease;
}

.skin-card:hover {
  border-color: var(--border-strong);
  transform: translateY(-1px);
}

.skin-card.selected {
  border-color: var(--skin-accent);
  box-shadow: 0 0 0 1px var(--skin-accent);
}

.skin-preview {
  height: 50px;
  padding: 8px;
  position: relative;
  overflow: hidden;
  display: flex;
  flex-direction: column;
  justify-content: flex-end;
  gap: 4px;
  border-bottom: 1px solid var(--border-subtle);
}

.skin-preview-glow {
  position: absolute;
  inset: 0;
  pointer-events: none;
}

.skin-preview-bar {
  position: relative;
  display: flex;
  gap: 4px;
  margin-bottom: auto;
}

.sp-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
}

.skin-preview-line {
  position: relative;
  height: 4px;
  width: 76%;
  border-radius: 999px;
}

.skin-preview-line.short {
  width: 44%;
}

.skin-meta {
  padding: 7px 8px;
  display: flex;
  flex-direction: column;
  gap: 1px;
}

.skin-name-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.skin-name {
  font-size: 11.5px;
  font-weight: 600;
  color: var(--text-primary);
}

.skin-check {
  color: var(--skin-accent);
}

.skin-sub {
  font-size: 10px;
  color: var(--text-muted);
}

/* General Groups */
.general-layout {
  gap: 16px;
}

.settings-group {
  display: flex;
  flex-direction: column;
  gap: 9px;
}

.group-label {
  font-size: 11px;
  font-weight: 700;
  color: var(--skin-accent);
  letter-spacing: 0.04em;
}

.toggle-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.toggle-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 8px 11px;
  border-radius: 9px;
  background: var(--bg-elevated);
  border: 1px solid var(--border-subtle);
  cursor: pointer;
}

.toggle-title {
  font-size: 12px;
  font-weight: 600;
  color: var(--text-primary);
}

.toggle-desc {
  font-size: 11px;
  color: var(--text-secondary);
}

.switch {
  width: 34px;
  height: 20px;
  border-radius: 999px;
  border: 1px solid var(--border-strong);
  background: var(--bg-root);
  padding: 2px;
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  transition: background 0.16s ease, border-color 0.16s ease;
  flex-shrink: 0;
}

.switch.on {
  background: var(--skin-accent);
  border-color: var(--skin-accent);
}

.switch-thumb {
  width: 14px;
  height: 14px;
  border-radius: 50%;
  background: #fff;
  transition: transform 0.16s ease;
}

.switch.on .switch-thumb {
  transform: translateX(14px);
}

.api-box {
  padding: 9px 11px;
  border-radius: 9px;
  background: var(--bg-elevated);
  border: 1px solid var(--border-subtle);
}

.hint-error {
  font-size: 11px;
  color: var(--danger);
}

/* Footer */
.modal-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 10px 16px;
  border-top: 1px solid var(--border-subtle);
  flex-shrink: 0;
}

.dirty-hint {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 11.5px;
  color: var(--text-secondary);
}

.dirty-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--skin-accent);
}

.footer-btns {
  display: inline-flex;
  gap: 8px;
}

.btn-secondary,
.btn-primary {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 6px 14px;
  border-radius: 7px;
  font-size: 12.5px;
  font-weight: 600;
  cursor: pointer;
}

.btn-secondary {
  background: transparent;
  border: 1px solid var(--border-strong);
  color: var(--text-secondary);
}

.btn-secondary:hover {
  background: var(--bg-hover);
  color: var(--text-primary);
}

.btn-primary {
  background: var(--skin-accent);
  border: 1px solid var(--skin-accent);
  color: var(--skin-accent-fg);
}

.btn-primary:hover {
  filter: brightness(1.06);
}
</style>
