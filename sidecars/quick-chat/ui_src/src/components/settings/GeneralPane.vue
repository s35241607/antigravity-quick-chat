<script setup lang="ts">
import {
  KeyRound,
  Keyboard,
  Zap,
} from 'lucide-vue-next'
import CustomSelect, { type SelectOption } from '../CustomSelect.vue'
import HotkeyRecorder from '../HotkeyRecorder.vue'
import ModelSelect from '../ModelSelect.vue'
import { useSettingsContext } from './context'

const { draft, models, quotaGroups, engineIcons, refreshingQuota, refreshQuota, hotkeyError, translateHotkeyError } = useSettingsContext()

type SecretKey = 'geminiApiKey' | 'anthropicApiKey'

function keyPlaceholder(key: SecretKey, unsetHint: string): string {
  if (draft.value[`${key}Clear`]) return '儲存後將刪除已保存的金鑰'
  return draft.value[`${key}Set`] ? '已設定（加密保存）；留空不變更，輸入新值即取代' : unsetHint
}

function toggleClear(key: SecretKey) {
  draft.value[`${key}Clear`] = !draft.value[`${key}Clear`]
  if (draft.value[`${key}Clear`]) draft.value[key] = ''
}

const idleOptions: SelectOption[] = [
  { value: 15, label: '15 分鐘' },
  { value: 30, label: '30 分鐘（推薦）' },
  { value: 60, label: '60 分鐘' },
  { value: 0, label: '停用自動回收' },
]
</script>

<template>
  <div class="pane-body general-layout">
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
          <span>預設模型（決定使用的引擎）</span>
          <ModelSelect
            v-model="draft.defaultModel"
            :models="models"
            :quota-groups="quotaGroups"
            :engine-icons="engineIcons"
            refreshable
            :refreshing="refreshingQuota"
            @refresh="refreshQuota"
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
          Gemini API Key（選填：啟用「API」分頁的 Gemini 模型）
        </span>
        <span class="api-input-row">
          <input
            v-model="draft.geminiApiKey"
            type="password"
            autocomplete="off"
            :disabled="draft.geminiApiKeyClear"
            :placeholder="keyPlaceholder('geminiApiKey', '到 aistudio.google.com 取得；留空則 API 分頁的 Gemini 顯示未連接')"
          />
          <button
            v-if="draft.geminiApiKeySet"
            type="button"
            class="btn-secondary api-clear-btn"
            @click.prevent="toggleClear('geminiApiKey')"
          >
            {{ draft.geminiApiKeyClear ? '復原' : '清除' }}
          </button>
        </span>
      </label>

      <label class="field api-box">
        <span class="label-inline">
          <KeyRound :size="12" />
          Anthropic API Key（選填：啟用「API」分頁的 Claude 模型）
        </span>
        <span class="api-input-row">
          <input
            v-model="draft.anthropicApiKey"
            type="password"
            autocomplete="off"
            :disabled="draft.anthropicApiKeyClear"
            :placeholder="keyPlaceholder('anthropicApiKey', '留空＝沿用 ANTHROPIC_API_KEY 環境變數或 ant auth login')"
          />
          <button
            v-if="draft.anthropicApiKeySet"
            type="button"
            class="btn-secondary api-clear-btn"
            @click.prevent="toggleClear('anthropicApiKey')"
          >
            {{ draft.anthropicApiKeyClear ? '復原' : '清除' }}
          </button>
        </span>
      </label>
    </div>
  </div>
</template>
