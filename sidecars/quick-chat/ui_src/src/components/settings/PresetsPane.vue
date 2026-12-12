<script setup lang="ts">
import { ref, computed } from 'vue'
import {
  Plus,
  Trash2,
} from 'lucide-vue-next'
import PresetIcon from '../PresetIcon.vue'
import ModelSelect from '../ModelSelect.vue'
import { type Preset } from '../../types'
import { useSettingsContext } from './context'

const { draft, models, quotaGroups, engineIcons, refreshingQuota, refreshQuota } = useSettingsContext()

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

const selectedPresetId = ref<string>(draft.value.presets[0]?.id || '')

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
</script>

<template>
  <div class="pane-body">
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
          <ModelSelect
            :model-value="selectedPreset.model || ''"
            :models="models"
            :quota-groups="quotaGroups"
            :engine-icons="engineIcons"
            :follow-default="draft.defaultModel"
            refreshable
            :refreshing="refreshingQuota"
            @update:model-value="(v) => (selectedPreset!.model = v)"
            @refresh="refreshQuota"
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
</template>
