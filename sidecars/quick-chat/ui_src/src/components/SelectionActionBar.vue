<script setup lang="ts">
import { computed, ref } from 'vue'
import { ChevronDown, ChevronUp, Sparkles, X } from 'lucide-vue-next'
import PresetIcon from './PresetIcon.vue'
import type { SelectionAction } from '../types'

const props = defineProps<{
  text: string
  actions: SelectionAction[]
}>()

const emit = defineEmits<{
  (e: 'run', action: SelectionAction): void
  (e: 'dismiss'): void
}>()

const expanded = ref(false)
const charCount = computed(() => Array.from(props.text).length)
const isLong = computed(() => props.text.length > 140 || props.text.includes('\n'))
</script>

<template>
  <div class="selection-bar qc-pop-in">
    <div class="sel-head">
      <div class="sel-title-row">
        <span class="sel-icon"><Sparkles :size="12" /></span>
        <span class="sel-title">反白快選動作</span>
        <span class="sel-count">{{ charCount }} 字</span>
      </div>
      <div class="sel-head-right">
        <button
          v-if="isLong"
          type="button"
          class="sel-toggle-btn"
          @click="expanded = !expanded"
        >
          <span>{{ expanded ? '收合' : '展開原文' }}</span>
          <ChevronUp v-if="expanded" :size="12" />
          <ChevronDown v-else :size="12" />
        </button>
        <button type="button" class="sel-close" title="取消反白動作 (Esc)" @click="emit('dismiss')">
          <X :size="13" />
        </button>
      </div>
    </div>

    <div class="sel-preview" :class="{ expanded }">{{ text }}</div>

    <div class="sel-actions">
      <button
        v-for="(act, idx) in actions"
        :key="act.id"
        type="button"
        class="sel-action-btn"
        :style="{ '--i': Math.min(idx, 9) }"
        :title="act.description || act.name"
        @click="emit('run', act)"
      >
        <span v-if="idx < 9" class="sel-num">{{ idx + 1 }}</span>
        <PresetIcon :name="act.icon || 'sparkles'" :size="12" class="sel-act-icon" />
        <span class="sel-act-name">{{ act.name }}</span>
      </button>
    </div>

    <div class="sel-hint">
      <span>按數字鍵 <span class="kbd">1</span>–<span class="kbd">{{ Math.min(actions.length, 9) }}</span> 立即執行，或在下方輸入自訂指令 + <span class="kbd">Enter</span></span>
    </div>
  </div>
</template>

<style scoped>
.selection-bar {
  position: relative;
  z-index: 6;
  margin: 10px 14px 0;
  padding: 10px 12px;
  border-radius: 11px;
  background: var(--bg-surface);
  border: 1px solid var(--skin-composer-focus);
  box-shadow: 0 6px 24px rgba(0, 0, 0, 0.22), var(--specular);
  display: flex;
  flex-direction: column;
  gap: 8px;
  flex-shrink: 0;
}

.sel-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.sel-title-row {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}

.sel-icon {
  width: 20px;
  height: 20px;
  border-radius: 6px;
  background: var(--skin-accent-soft);
  color: var(--skin-accent);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.sel-title {
  font-size: 12px;
  font-weight: 600;
  color: var(--text-primary);
}

.sel-count {
  font-family: var(--font-mono);
  font-size: 10.5px;
  padding: 1px 6px;
  border-radius: 999px;
  background: var(--bg-elevated);
  color: var(--text-muted);
  white-space: nowrap;
  flex-shrink: 0;
}

.sel-head-right {
  display: inline-flex;
  align-items: center;
  gap: 4px;
}

.sel-toggle-btn {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  padding: 2px 7px;
  border-radius: 6px;
  border: 1px solid var(--border-subtle);
  background: var(--bg-elevated);
  color: var(--text-secondary);
  font-size: 11px;
  cursor: pointer;
  white-space: nowrap;
  flex-shrink: 0;
}

.sel-toggle-btn:hover {
  color: var(--text-primary);
  border-color: var(--border-strong);
}

.sel-close {
  width: 22px;
  height: 22px;
  border-radius: 6px;
  border: none;
  background: transparent;
  color: var(--text-muted);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
}

.sel-close:hover {
  background: var(--bg-hover);
  color: var(--text-primary);
}

.sel-preview {
  padding: 7px 10px;
  border-radius: 8px;
  background: var(--bg-elevated);
  border: 1px solid var(--border-subtle);
  font-size: 12.5px;
  line-height: 1.5;
  color: var(--text-secondary);
  white-space: pre-wrap;
  word-break: break-word;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
  user-select: text;
}

.sel-preview.expanded {
  display: block;
  max-height: 140px;
  overflow-y: auto;
}

.sel-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.sel-action-btn {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  height: 28px;
  padding: 0 9px 0 6px;
  border-radius: 8px;
  border: 1px solid var(--border-subtle);
  background: var(--bg-elevated);
  color: var(--text-primary);
  font-size: 12px;
  font-weight: 500;
  cursor: pointer;
  transition:
    background-color var(--dur-fast) ease,
    border-color var(--dur-fast) ease,
    color var(--dur-fast) ease,
    transform var(--dur-fast) var(--ease-out);
  white-space: nowrap;
  flex-shrink: 0;
}

.sel-action-btn:hover {
  background: var(--skin-accent-soft);
  border-color: var(--skin-accent);
  color: var(--skin-accent);
}

/* The number badge lights up with its chip, as on the floating toolbar. */
.sel-action-btn:hover .sel-num {
  background: var(--skin-accent);
  border-color: transparent;
  color: var(--skin-accent-fg);
}

/* Full motion: the chips rise in one after another (the bar itself opens with
   main.css qc-pop-in), lift on hover and sink when pressed. */
html[data-motion='full'] .sel-action-btn {
  animation: selChipIn var(--dur-base) var(--ease-out) backwards;
  animation-delay: calc(60ms + var(--i, 0) * 24ms);
}

html[data-motion='full'] .sel-action-btn:hover {
  transform: translateY(-1px);
}

html[data-motion='full'] .sel-action-btn:active {
  transform: scale(0.95);
}

@keyframes selChipIn {
  from {
    opacity: 0;
    transform: translateY(4px);
  }
}

.sel-num {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 16px;
  height: 16px;
  padding: 0 4px;
  border-radius: 4px;
  background: var(--bg-kbd);
  border: 1px solid var(--border-subtle);
  font-family: var(--font-mono);
  font-size: 10px;
  font-weight: 600;
  color: var(--text-secondary);
  /* The digit switches colour halfway through the badge fill instead of blending:
     blended, both pass through the same mid colour and the digit vanishes. */
  transition:
    background-color var(--dur-fast) ease,
    color 0s linear calc(var(--dur-fast) / 2);
}

.sel-act-icon {
  color: var(--skin-accent);
  flex-shrink: 0;
}

.sel-act-name {
  white-space: nowrap;
}

.sel-hint {
  font-size: 11px;
  color: var(--text-muted);
  display: flex;
  align-items: center;
}
</style>
