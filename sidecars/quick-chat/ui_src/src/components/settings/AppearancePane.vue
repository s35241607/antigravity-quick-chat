<script setup lang="ts">
import { computed } from 'vue'
import {
  Moon,
  Sun,
  ZoomIn,
  RotateCcw,
} from 'lucide-vue-next'
import { THEME_SKINS, type ThemeSkin } from '../../types'
import { useSettingsContext } from './context'
import ThemeSkinCard from '../ThemeSkinCard.vue'

const { draft, previewTheme, previewZoom } = useSettingsContext()

const zoomPresets = [80, 90, 100, 110, 125]

const darkSkins = computed(() => THEME_SKINS.filter((s) => !s.isLight))
const lightSkins = computed(() => THEME_SKINS.filter((s) => s.isLight))

function pickTheme(skinId: ThemeSkin) {
  draft.value.theme = skinId
  previewTheme(skinId)
}

function updateDraftZoom(nextZoom: number, commitPreview = true) {
  const clamped = Math.max(70, Math.min(150, Math.round(nextZoom)))
  draft.value.uiZoom = clamped
  if (commitPreview) {
    previewZoom(clamped, draft.value.scaleWindowWithZoom)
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
  previewZoom(draft.value.uiZoom, draft.value.scaleWindowWithZoom)
}
</script>

<template>
  <div class="pane-body appearance-body">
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
        <ThemeSkinCard
          v-for="skin in darkSkins"
          :key="skin.id"
          :skin="skin"
          :selected="draft.theme === skin.id"
          @pick="pickTheme(skin.id)"
        />
      </div>
    </div>

    <div class="skin-section">
      <div class="skin-section-head">
        <Sun :size="13" />
        <span>亮色系</span>
        <span class="skin-count">{{ lightSkins.length }}</span>
      </div>
      <div class="skin-grid">
        <ThemeSkinCard
          v-for="skin in lightSkins"
          :key="skin.id"
          :skin="skin"
          :selected="draft.theme === skin.id"
          @pick="pickTheme(skin.id)"
        />
      </div>
    </div>
  </div>
</template>
