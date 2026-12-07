<script setup lang="ts">
import { ref, computed } from 'vue'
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
} from 'lucide-vue-next'
import PresetIcon from './PresetIcon.vue'
import CustomSelect, { type SelectOption } from './CustomSelect.vue'
import HotkeyRecorder from './HotkeyRecorder.vue'
import { THEME_SKINS, type AppSettings, type ModelOption, type Preset, type ThemeSkin } from '../types'

const props = defineProps<{
  settings: AppSettings
  models: ModelOption[]
  hotkeyError: string | null
  translateHotkeyError: string | null
}>()

const emit = defineEmits<{
  (e: 'close'): void
  (e: 'save', nextSettings: AppSettings): void
  (e: 'preview-theme', skin: ThemeSkin): void
  (e: 'preview-zoom', zoom: number, scaleWindow: boolean): void
}>()

const activeTab = ref<'presets' | 'appearance' | 'general'>('presets')
const draft = ref<AppSettings>(JSON.parse(JSON.stringify(props.settings)))
if (typeof draft.value.uiZoom !== 'number') draft.value.uiZoom = 100
if (typeof draft.value.scaleWindowWithZoom !== 'boolean') draft.value.scaleWindowWithZoom = true
const selectedPresetId = ref<string>(draft.value.presets[0]?.id || '')
const zoomPresets = [80, 90, 100, 110, 125]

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

const idleOptions: SelectOption[] = [
  { value: 15, label: '15 分鐘' },
  { value: 30, label: '30 分鐘（推薦）' },
  { value: 60, label: '60 分鐘' },
  { value: 0, label: '停用自動回收' },
]

const selectedPreset = computed<Preset | undefined>(() =>
  draft.value.presets.find((p) => p.id === selectedPresetId.value)
)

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

function updateDraftZoom(nextZoom: number) {
  const clamped = Math.max(70, Math.min(150, Math.round(nextZoom)))
  draft.value.uiZoom = clamped
  emit('preview-zoom', clamped, draft.value.scaleWindowWithZoom)
}

function onZoomSliderInput(e: Event) {
  const val = Number((e.target as HTMLInputElement).value)
  if (!Number.isNaN(val)) {
    updateDraftZoom(val)
  }
}

function toggleScaleWindowWithZoom() {
  draft.value.scaleWindowWithZoom = !draft.value.scaleWindowWithZoom
  emit('preview-zoom', draft.value.uiZoom, draft.value.scaleWindowWithZoom)
}

function addPreset() {
  const id = `preset-${Date.now()}`
  const newPreset: Preset = {
    id,
    name: '新主題',
    icon: 'sparkles',
    accent: accentPalette[draft.value.presets.length % accentPalette.length],
    description: '自訂快速提問主題',
    systemPrompt: '你是一位簡潔、專業且樂於助人的繁體中文助手。請直接針對重點回答。',
    model: '',
    starters: ['幫我整理這段重點', '用簡單的方式解釋這個概念'],
  }
  draft.value.presets.push(newPreset)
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

function handleSave() {
  emit('save', JSON.parse(JSON.stringify(draft.value)))
}
</script>

<template>
  <div class="modal-backdrop" @mousedown.self="emit('close')">
    <div class="modal-card">
      <div class="modal-header">
        <div class="modal-tabs">
          <button
            type="button"
            class="tab-btn"
            :class="{ active: activeTab === 'presets' }"
            @click="activeTab = 'presets'"
          >
            <Layers :size="13" />
            <span>主題與角色</span>
          </button>
          <button
            type="button"
            class="tab-btn"
            :class="{ active: activeTab === 'appearance' }"
            @click="activeTab = 'appearance'"
          >
            <Palette :size="13" />
            <span>風格主題</span>
          </button>
          <button
            type="button"
            class="tab-btn"
            :class="{ active: activeTab === 'general' }"
            @click="activeTab = 'general'"
          >
            <Sliders :size="13" />
            <span>熱鍵與速度</span>
          </button>
        </div>
        <button type="button" class="icon-close" @click="emit('close')" title="關閉">
          <X :size="15" />
        </button>
      </div>

      <!-- TAB 1: Presets -->
      <div v-if="activeTab === 'presets'" class="modal-body presets-layout">
        <div class="preset-list">
          <button
            v-for="p in draft.presets"
            :key="p.id"
            type="button"
            class="preset-item"
            :class="{ active: p.id === selectedPresetId }"
            @click="selectedPresetId = p.id"
          >
            <span
              class="mini-badge"
              :style="{ color: p.accent, background: p.accent + '1c', borderColor: p.accent + '38' }"
            >
              <PresetIcon :name="p.icon" :size="12" />
            </span>
            <span class="preset-name">{{ p.name || '未命名' }}</span>
          </button>

          <button type="button" class="add-preset-btn" @click="addPreset">
            <Plus :size="13" />
            <span>新增主題</span>
          </button>
        </div>

        <div v-if="selectedPreset" class="preset-editor">
          <div class="two-col">
            <label class="field">
              <span>主題名稱</span>
              <input v-model="selectedPreset.name" type="text" placeholder="例如：翻譯、閒聊" />
            </label>
            <label class="field">
              <span>簡介</span>
              <input v-model="selectedPreset.description" type="text" placeholder="一句話描述用途" />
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

          <div v-if="draft.presets.length > 1" class="danger-zone">
            <button type="button" class="delete-btn" @click="deletePreset(selectedPreset.id)">
              <Trash2 :size="12" />
              <span>刪除此主題</span>
            </button>
          </div>
        </div>
      </div>

      <!-- TAB 2: Appearance Skins (Zoom + Instant Live Preview + Dark/Light Sections) -->
      <div v-else-if="activeTab === 'appearance'" class="modal-body appearance-body">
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
                縮放介面時以視窗中心為基準同步調整大小，並自動限制在目前螢幕工作區內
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

      <!-- TAB 3: General & Speed -->
      <div v-else class="modal-body general-layout">
        <div class="two-col">
          <div class="field">
            <span class="label-inline">
              <Keyboard :size="13" />
              喚出／隱藏熱鍵（點擊錄製）
            </span>
            <HotkeyRecorder v-model="draft.hotkey" />
            <small v-if="hotkeyError" class="hint-error">{{ hotkeyError }}</small>
          </div>

          <div class="field">
            <span class="label-inline">
              <Keyboard :size="13" />
              反白文字一鍵翻譯（點擊錄製）
            </span>
            <HotkeyRecorder v-model="draft.translateHotkey" :allow-empty="true" />
            <small v-if="translateHotkeyError" class="hint-error">{{ translateHotkeyError }}</small>
          </div>
        </div>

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

        <div class="toggle-row" @click="draft.autoSpeakWord = !draft.autoSpeakWord">
          <div>
            <div class="toggle-title">單字翻譯自動發音</div>
            <div class="toggle-desc">查詢單字或短片語時自動朗讀第一個譯詞（翻長句時不自動播）</div>
          </div>
          <button type="button" class="switch" :class="{ on: draft.autoSpeakWord }" role="switch" :aria-checked="draft.autoSpeakWord">
            <span class="switch-thumb" />
          </button>
        </div>

        <div class="toggle-row" @click="draft.hideOnBlur = !draft.hideOnBlur">
          <div>
            <div class="toggle-title">取消置頂時點視窗外自動收起</div>
            <div class="toggle-desc">非釘選狀態下點回原本工作視窗即自動隱藏，不干擾工作畫面</div>
          </div>
          <button type="button" class="switch" :class="{ on: draft.hideOnBlur }" role="switch" :aria-checked="draft.hideOnBlur">
            <span class="switch-thumb" />
          </button>
        </div>

        <div class="toggle-row" @click="draft.hideAfterCopy = !draft.hideAfterCopy">
          <div>
            <div class="toggle-title">鍵盤快捷複製後自動隱藏視窗</div>
            <div class="toggle-desc">按 Ctrl + Shift + C 複製最新譯文後自動收起，方便直接貼回原視窗</div>
          </div>
          <button type="button" class="switch" :class="{ on: draft.hideAfterCopy }" role="switch" :aria-checked="draft.hideAfterCopy">
            <span class="switch-thumb" />
          </button>
        </div>

        <div class="toggle-row" @click="draft.prewarmEnabled = !draft.prewarmEnabled">
          <div>
            <div class="toggle-title">背景預熱啟動（加快首次回覆）</div>
            <div class="toggle-desc">喚出視窗、切換主題或清空後在背景先啟動 agy（零額外額度消耗），縮短冷啟動等待</div>
          </div>
          <button type="button" class="switch" :class="{ on: draft.prewarmEnabled }" role="switch" :aria-checked="draft.prewarmEnabled">
            <span class="switch-thumb" />
          </button>
        </div>

        <div class="toggle-row" @click="draft.launchAtLogin = !draft.launchAtLogin">
          <div>
            <div class="toggle-title">Windows 開機自動啟動</div>
            <div class="toggle-desc">開機即常駐背景，不用先開啟 Antigravity App 也能按熱鍵呼叫</div>
          </div>
          <button type="button" class="switch" :class="{ on: draft.launchAtLogin }" role="switch" :aria-checked="draft.launchAtLogin">
            <span class="switch-thumb" />
          </button>
        </div>

        <div class="toggle-row" @click="draft.alwaysOnTop = !draft.alwaysOnTop">
          <div>
            <div class="toggle-title">視窗永遠置頂（Always on Top）</div>
            <div class="toggle-desc">保持懸浮於最上層，方便對照翻譯或查資料</div>
          </div>
          <button type="button" class="switch" :class="{ on: draft.alwaysOnTop }" role="switch" :aria-checked="draft.alwaysOnTop">
            <span class="switch-thumb" />
          </button>
        </div>

        <div class="toggle-row" @click="draft.autoCleanConversations = !draft.autoCleanConversations">
          <div>
            <div class="toggle-title">清空或結束時自動刪除暫存紀錄</div>
            <div class="toggle-desc">執行 /clear 或結束時自動清理背景 agy CLI 暫存檔</div>
          </div>
          <button
            type="button"
            class="switch"
            :class="{ on: draft.autoCleanConversations }"
            role="switch"
            :aria-checked="draft.autoCleanConversations"
          >
            <span class="switch-thumb" />
          </button>
        </div>

        <label class="field api-box">
          <span class="label-inline">
            <Zap :size="13" />
            Gemini API Key（選填：0.5 秒極速純聊＋原生看圖）
          </span>
          <input
            v-model="draft.geminiApiKey"
            type="password"
            placeholder="留空＝自動沿用 Antigravity 帳號額度；填入＝直連 Gemini 2.5 Flash 極速串流"
          />
          <small class="hint">
            僅儲存於本機設定檔。留空時完全使用 Antigravity 額度，免額外付費。
          </small>
        </label>
      </div>

      <div class="modal-footer">
        <button type="button" class="btn-secondary" @click="emit('close')">取消</button>
        <button type="button" class="btn-primary" @click="handleSave">
          <Check :size="13" />
          <span>儲存套用</span>
        </button>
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
  padding: 16px;
}

.modal-card {
  width: 100%;
  max-width: 650px;
  max-height: 100%;
  background: var(--bg-surface);
  border: 1px solid var(--border-strong);
  border-radius: 13px;
  box-shadow: var(--shadow-modal);
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.modal-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 9px 12px;
  border-bottom: 1px solid var(--border-subtle);
}

.modal-tabs {
  display: flex;
  gap: 3px;
  background: var(--bg-root);
  padding: 3px;
  border-radius: 9px;
  border: 1px solid var(--border-subtle);
}

.tab-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 5px 11px;
  border-radius: 6px;
  border: 1px solid transparent;
  background: transparent;
  color: var(--text-secondary);
  font-size: 12px;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.14s ease;
}

.tab-btn:hover {
  color: var(--text-primary);
}

.tab-btn.active {
  background: var(--bg-surface);
  border-color: var(--border-subtle);
  color: var(--skin-accent);
  font-weight: 600;
  box-shadow: var(--specular);
}

.icon-close {
  background: transparent;
  border: none;
  color: var(--text-muted);
  width: 26px;
  height: 26px;
  border-radius: 6px;
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
}

.icon-close:hover {
  background: var(--bg-hover);
  color: var(--text-primary);
}

.modal-body {
  flex: 1;
  overflow-y: auto;
  padding: 14px;
}

.presets-layout {
  display: grid;
  grid-template-columns: 152px 1fr;
  gap: 14px;
  min-height: 360px;
}

.preset-list {
  display: flex;
  flex-direction: column;
  gap: 3px;
  border-right: 1px solid var(--border-subtle);
  padding-right: 10px;
}

.preset-item {
  display: flex;
  align-items: center;
  gap: 8px;
  width: 100%;
  padding: 7px 8px;
  border-radius: 8px;
  border: 1px solid transparent;
  background: transparent;
  color: var(--text-secondary);
  text-align: left;
  font-size: 12.5px;
  cursor: pointer;
}

.preset-item:hover {
  background: var(--bg-hover);
  color: var(--text-primary);
}

.preset-item.active {
  background: var(--bg-elevated);
  border-color: var(--border-subtle);
  box-shadow: var(--specular);
  color: var(--text-primary);
  font-weight: 600;
}

.mini-badge {
  width: 20px;
  height: 20px;
  border-radius: 6px;
  border: 1px solid transparent;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.preset-name {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.add-preset-btn {
  margin-top: 6px;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 5px;
  padding: 6px;
  border-radius: 8px;
  border: 1px dashed var(--border-strong);
  background: transparent;
  color: var(--text-secondary);
  font-size: 12px;
  cursor: pointer;
}

.add-preset-btn:hover {
  background: var(--bg-hover);
  color: var(--text-primary);
}

.preset-editor {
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

.field > span {
  font-size: 11.5px;
  font-weight: 600;
  color: var(--text-secondary);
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

.icon-grid {
  display: grid;
  grid-template-columns: repeat(8, 1fr);
  gap: 5px;
}

.icon-choice {
  height: 30px;
  border-radius: 7px;
  border: 1px solid var(--border-subtle);
  background: var(--bg-elevated);
  color: var(--text-secondary);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  transition: all 0.12s ease;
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

.danger-zone {
  display: flex;
  justify-content: flex-end;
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

/* Appearance Sections & Grid */
.appearance-body {
  display: flex;
  flex-direction: column;
  gap: 16px;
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
  gap: 8px;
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
  transition: all 0.14s ease;
}

.zoom-reset-link:hover {
  border-color: var(--border-strong);
  color: var(--text-primary);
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
  flex-shrink: 0;
}

.zoom-slider {
  flex: 1;
  accent-color: var(--skin-accent);
  cursor: pointer;
  height: 4px;
}

.zoom-presets {
  display: flex;
  align-items: center;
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
  font-weight: 500;
  cursor: pointer;
  transition: all 0.14s ease;
}

.zoom-preset-btn:hover {
  border-color: var(--border-strong);
  color: var(--text-primary);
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
  gap: 9px;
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
  transition: all 0.15s ease;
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
  height: 58px;
  padding: 9px;
  position: relative;
  overflow: hidden;
  display: flex;
  flex-direction: column;
  justify-content: flex-end;
  gap: 5px;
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
  gap: 5px;
  margin-bottom: auto;
}

.sp-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
}

.skin-preview-line {
  position: relative;
  height: 5px;
  width: 76%;
  border-radius: 999px;
}

.skin-preview-line.short {
  width: 44%;
}

.skin-meta {
  padding: 8px 9px;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.skin-name-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.skin-name {
  font-size: 12px;
  font-weight: 600;
  color: var(--text-primary);
}

.skin-check {
  color: var(--skin-accent);
}

.skin-sub {
  font-size: 10.5px;
  color: var(--text-muted);
}

.general-layout {
  display: flex;
  flex-direction: column;
  gap: 11px;
}

.api-box {
  padding: 10px 12px;
  border-radius: 9px;
  background: var(--bg-elevated);
  border: 1px solid var(--border-subtle);
}

.hint {
  font-size: 11.5px;
  color: var(--text-muted);
}

.hint-error {
  font-size: 11.5px;
  color: var(--danger);
}

.toggle-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 9px 12px;
  border-radius: 9px;
  background: var(--bg-elevated);
  border: 1px solid var(--border-subtle);
  cursor: pointer;
}

.toggle-title {
  font-size: 12.5px;
  font-weight: 600;
}

.toggle-desc {
  font-size: 11.5px;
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

.modal-footer {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
  padding: 10px 14px;
  border-top: 1px solid var(--border-subtle);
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
