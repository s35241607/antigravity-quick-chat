<script setup lang="ts">
import { ref } from 'vue'
import { Check, Copy, Wrench } from 'lucide-vue-next'
import type { LocalToolResult } from '../types'

defineProps<{
  result: LocalToolResult
}>()

const emit = defineEmits<{
  (e: 'copy', text: string): void
}>()

const copiedIdx = ref<number | null>(null)

function handleCopy(idx: number, val: string) {
  emit('copy', val)
  copiedIdx.value = idx
  window.setTimeout(() => {
    if (copiedIdx.value === idx) copiedIdx.value = null
  }, 1500)
}
</script>

<template>
  <div class="tool-card">
    <div class="tool-head">
      <div class="tool-head-left">
        <span class="tool-badge-icon"><Wrench :size="12" /></span>
        <span class="tool-title">{{ result.title }}</span>
        <span v-if="result.subtitle" class="tool-sub">{{ result.subtitle }}</span>
      </div>
      <span class="local-pill">本地零額度</span>
    </div>

    <div class="tool-items">
      <div
        v-for="(item, idx) in result.items"
        :key="idx"
        class="tool-item"
        :class="{ block: Boolean(item.codeLang) || item.value.includes('\n') }"
      >
        <div class="item-top">
          <div class="item-label-row">
            <span v-if="item.swatch" class="color-swatch" :style="{ background: item.swatch }" />
            <span class="item-label">{{ item.label }}</span>
            <span
              v-if="item.badge"
              class="item-status-badge"
              :class="item.badgeTone || 'accent'"
            >
              {{ item.badge }}
            </span>
          </div>
          <button
            v-if="item.copyable !== false"
            type="button"
            class="item-copy-btn"
            :class="{ copied: copiedIdx === idx }"
            @click="handleCopy(idx, item.value)"
          >
            <Check v-if="copiedIdx === idx" :size="11" />
            <Copy v-else :size="11" />
            <span>{{ copiedIdx === idx ? '已複製' : '複製' }}</span>
          </button>
        </div>

        <pre v-if="item.codeLang || item.value.includes('\n')" class="item-code">{{ item.value }}</pre>
        <div v-else class="item-val" :class="{ mono: item.mono }">{{ item.value }}</div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.tool-card {
  width: 100%;
  padding: 10px 12px 11px;
  border-radius: 11px;
  background: var(--bg-surface);
  border: 1px solid var(--border-subtle);
  box-shadow: var(--specular);
}

.tool-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 9px;
}

.tool-head-left {
  display: flex;
  align-items: center;
  gap: 7px;
  min-width: 0;
}

.tool-badge-icon {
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

.tool-title {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--text-primary);
  white-space: nowrap;
}

.tool-sub {
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--text-muted);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.local-pill {
  font-size: 10px;
  font-weight: 600;
  padding: 2px 7px;
  border-radius: 999px;
  background: var(--skin-accent-soft);
  color: var(--skin-accent);
  white-space: nowrap;
  flex-shrink: 0;
}

.tool-items {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.tool-item {
  padding: 7px 10px;
  border-radius: 8px;
  background: var(--bg-elevated);
  border: 1px solid var(--border-subtle);
}

.item-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 3px;
}

.item-label-row {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  min-width: 0;
}

.color-swatch {
  width: 13px;
  height: 13px;
  border-radius: 4px;
  border: 1px solid var(--border-strong);
  flex-shrink: 0;
}

.item-label {
  font-size: 11px;
  font-weight: 600;
  color: var(--text-muted);
}

.item-status-badge {
  font-size: 10px;
  font-weight: 600;
  padding: 1px 6px;
  border-radius: 999px;
}

.item-status-badge.success {
  background: rgba(52, 211, 153, 0.16);
  color: var(--success);
}

.item-status-badge.danger {
  background: var(--danger-soft);
  color: var(--danger);
}

.item-status-badge.warning {
  background: rgba(251, 191, 36, 0.16);
  color: var(--warning);
}

.item-status-badge.accent {
  background: var(--skin-accent-soft);
  color: var(--skin-accent);
}

.item-copy-btn {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  height: 22px;
  padding: 0 7px;
  border-radius: 6px;
  border: 1px solid var(--border-subtle);
  background: var(--bg-surface);
  color: var(--text-secondary);
  font-size: 10.5px;
  font-weight: 500;
  cursor: pointer;
  flex-shrink: 0;
  transition: all 0.13s ease;
}

.item-copy-btn:hover {
  border-color: var(--skin-accent);
  color: var(--skin-accent);
  background: var(--skin-accent-soft);
}

.item-copy-btn.copied {
  color: var(--success);
  border-color: var(--success);
}

.item-val {
  font-size: 13px;
  color: var(--text-primary);
  word-break: break-all;
  line-height: 1.5;
  user-select: text;
}

.item-val.mono {
  font-family: var(--font-mono);
  font-size: 12.5px;
}

.item-code {
  margin: 4px 0 0;
  padding: 8px 10px;
  border-radius: 7px;
  background: var(--bg-code);
  border: 1px solid var(--border-subtle);
  font-family: var(--font-mono);
  font-size: 12px;
  line-height: 1.52;
  color: var(--text-primary);
  overflow-x: auto;
  max-height: 240px;
  overflow-y: auto;
  white-space: pre;
  user-select: text;
}
</style>
