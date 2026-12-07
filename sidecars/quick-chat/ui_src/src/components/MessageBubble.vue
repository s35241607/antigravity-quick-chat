<script setup lang="ts">
import { computed, ref } from 'vue'
import { Copy, Check, AlertCircle, Volume2, Square, Loader2, ClipboardPaste } from 'lucide-vue-next'
import PresetIcon from './PresetIcon.vue'
import ToolResultCard from './ToolResultCard.vue'
import type { ChatMessage } from '../types'
import { renderMarkdown } from '../utils/markdown'
import { parseTranslation, stripStreamingTags } from '../utils/translationParser'
import { loadingKey, playingKey, toggleSpeak } from '../utils/tts'

const props = defineProps<{
  message: ChatMessage
  presetId: string
  presetName: string
  presetIcon: string
  presetAccent: string
  canPasteBack?: boolean
}>()

const emit = defineEmits<{
  (e: 'copy', text: string): void
  (e: 'paste-back', text: string): void
  (e: 'preview-image', src: string): void
}>()

const copiedKey = ref<string | null>(null)

const isTranslatePreset = computed(() => props.presetId === 'translate')

const parsed = computed(() => {
  if (props.message.role !== 'assistant' || props.message.streaming || props.message.error) {
    return null
  }
  const res = parseTranslation(props.message.content)
  return res.structured ? res : null
})

const renderedHtml = computed(() => {
  if (props.message.role === 'user') return ''
  const raw = props.message.streaming
    ? stripStreamingTags(props.message.content)
    : props.message.content
  return renderMarkdown(raw)
})

const renderedNotesHtml = computed(() => {
  if (!parsed.value?.notes) return ''
  return renderMarkdown(parsed.value.notes)
})

const fallbackSpeakText = computed(() => {
  const firstLine = (props.message.content || '').split('\n').find((l) => l.trim()) || ''
  return firstLine.replace(/\([^)]*\)/g, '').trim()
})

function triggerCopy(key: string, text: string) {
  emit('copy', text)
  copiedKey.value = key
  window.setTimeout(() => {
    if (copiedKey.value === key) copiedKey.value = null
  }, 1500)
}

function handleCopyAllItems() {
  if (!parsed.value?.items.length) return
  const joined = parsed.value.items.map((i) => i.text).join(' / ')
  triggerCopy('all-items', joined)
}

function speakKey(slot: string, slow = false): string {
  return `${props.message.id}:${slot}:${slow ? 'slow' : 'norm'}`
}

function isSpeaking(slot: string, slow = false): boolean {
  return playingKey.value === speakKey(slot, slow)
}

function isLoadingSpeak(slot: string, slow = false): boolean {
  return loadingKey.value === speakKey(slot, slow)
}

function handleSpeak(slot: string, text: string, lang = '', slow = false) {
  toggleSpeak(speakKey(slot, slow), text, lang, slow)
}

function handleMarkdownClick(event: MouseEvent) {
  const target = event.target as HTMLElement | null
  if (!target) return
  const btn = target.closest('.code-copy-btn') as HTMLButtonElement | null
  if (!btn) return
  const encoded = btn.getAttribute('data-code') || ''
  try {
    const rawCode = decodeURIComponent(encoded)
    emit('copy', rawCode)
    const oldText = btn.textContent
    btn.textContent = '已複製'
    btn.classList.add('copied')
    window.setTimeout(() => {
      btn.textContent = oldText || '複製'
      btn.classList.remove('copied')
    }, 1500)
  } catch {
    // ignore
  }
}
</script>

<template>
  <div class="msg-block" :class="message.role">
    <template v-if="message.role === 'user'">
      <div class="user-pill">
        <div v-if="message.actionLabel" class="user-action-tag">{{ message.actionLabel }}</div>
        <div v-if="message.images && message.images.length" class="user-images">
          <img
            v-for="img in message.images"
            :key="img.id"
            :src="img.dataUrl"
            :alt="img.name"
            class="user-thumb"
            title="點擊放大"
            @click="emit('preview-image', img.dataUrl)"
          />
        </div>
        <div v-if="message.content" class="user-text">{{ message.content }}</div>
      </div>
    </template>

    <template v-else-if="message.toolResult">
      <ToolResultCard :result="message.toolResult" @copy="(t) => emit('copy', t)" />
    </template>

    <template v-else>
      <div class="assistant-card">
        <div class="assistant-head">
          <div class="assistant-id">
            <span
              class="squircle-badge"
              :style="{
                color: presetAccent,
                background: presetAccent + '1a',
                borderColor: presetAccent + '38',
              }"
            >
              <PresetIcon :name="presetIcon" :size="12" :stroke-width="2" />
            </span>
            <span class="assistant-label">{{ presetName }}</span>
            <span v-if="message.durationSeconds" class="meta-time">
              {{ message.durationSeconds.toFixed(1) }}s
            </span>
          </div>

          <div
            v-if="!message.streaming && message.content && !message.error"
            class="head-actions"
            :class="{ visible: isTranslatePreset && !parsed }"
          >
            <!-- Fallback TTS button for untagged translate replies -->
            <button
              v-if="isTranslatePreset && !parsed && fallbackSpeakText"
              type="button"
              class="mini-action"
              :class="{ active: isSpeaking('fallback') }"
              title="朗讀譯文"
              @click="handleSpeak('fallback', fallbackSpeakText)"
            >
              <Loader2 v-if="isLoadingSpeak('fallback')" :size="12" class="spin" />
              <Square v-else-if="isSpeaking('fallback')" :size="10" />
              <Volume2 v-else :size="12" />
              <span>{{ isSpeaking('fallback') ? '停止' : '朗讀' }}</span>
            </button>

            <button
              v-if="parsed && parsed.items.length > 1"
              type="button"
              class="mini-action"
              :class="{ copied: copiedKey === 'all-items' }"
              title="複製全部譯詞"
              @click="handleCopyAllItems"
            >
              <Check v-if="copiedKey === 'all-items'" :size="12" />
              <Copy v-else :size="12" />
              <span>{{ copiedKey === 'all-items' ? '已複製' : '複製全部' }}</span>
            </button>

            <button
              v-if="!parsed && canPasteBack"
              type="button"
              class="mini-action"
              title="複製並貼回原本視窗 (Ctrl + Shift + V)"
              @click="emit('paste-back', message.content)"
            >
              <ClipboardPaste :size="12" />
              <span>貼回</span>
            </button>

            <button
              v-if="!parsed"
              type="button"
              class="mini-action"
              :class="{ copied: copiedKey === 'full' }"
              :title="copiedKey === 'full' ? '已複製' : '複製整段'"
              @click="triggerCopy('full', message.content)"
            >
              <Check v-if="copiedKey === 'full'" :size="12" />
              <Copy v-else :size="12" />
              <span>{{ copiedKey === 'full' ? '已複製' : '複製' }}</span>
            </button>
          </div>
        </div>

        <div class="assistant-content">
          <div v-if="message.error" class="error-box">
            <AlertCircle :size="14" />
            <span>{{ message.content }}</span>
          </div>

          <!-- Structured Translation Card View -->
          <div v-else-if="parsed" class="translation-view">
            <!-- Main Sentence Block -->
            <div v-if="parsed.main" class="trans-main-box">
              <div class="trans-main-text">{{ parsed.main.text }}</div>
              <div class="trans-toolbar">
                <div class="toolbar-left">
                  <button
                    type="button"
                    class="pill-btn"
                    :class="{ active: isSpeaking('main') }"
                    @click="handleSpeak('main', parsed.main.text, parsed.main.lang, false)"
                  >
                    <Loader2 v-if="isLoadingSpeak('main')" :size="12" class="spin" />
                    <Square v-else-if="isSpeaking('main')" :size="10" />
                    <Volume2 v-else :size="13" />
                    <span>{{ isSpeaking('main') ? '停止朗讀' : '朗讀整段' }}</span>
                  </button>

                  <button
                    type="button"
                    class="pill-btn subtle"
                    :class="{ active: isSpeaking('main', true) }"
                    title="0.75 倍慢速發音"
                    @click="handleSpeak('main', parsed.main.text, parsed.main.lang, true)"
                  >
                    <Loader2 v-if="isLoadingSpeak('main', true)" :size="11" class="spin" />
                    <span v-else>0.75x</span>
                  </button>
                </div>

                <div class="toolbar-right">
                  <button
                    v-if="canPasteBack"
                    type="button"
                    class="pill-btn"
                    title="複製並貼回原本視窗 (Ctrl + Shift + V)"
                    @click="emit('paste-back', parsed.main.text)"
                  >
                    <ClipboardPaste :size="12" />
                    <span>貼回原視窗</span>
                  </button>

                  <button
                    type="button"
                    class="pill-btn primary-copy"
                    :class="{ copied: copiedKey === 'main' }"
                    @click="triggerCopy('main', parsed.main.text)"
                  >
                    <Check v-if="copiedKey === 'main'" :size="12" />
                    <Copy v-else :size="12" />
                    <span>{{ copiedKey === 'main' ? '已複製整段' : '複製整段' }}</span>
                  </button>
                </div>
              </div>
            </div>

            <!-- Word / Phrase Items -->
            <div v-if="parsed.items.length" class="trans-items">
              <div v-for="(item, idx) in parsed.items" :key="idx" class="trans-item-row">
                <div class="item-info">
                  <span class="item-term">{{ item.text }}</span>
                  <span v-if="item.note" class="item-note">{{ item.note }}</span>
                </div>
                <div class="item-actions">
                  <button
                    type="button"
                    class="row-icon-btn"
                    :class="{ active: isSpeaking(`item-${idx}`) }"
                    title="朗讀發音"
                    @click="handleSpeak(`item-${idx}`, item.text, item.lang, false)"
                  >
                    <Loader2 v-if="isLoadingSpeak(`item-${idx}`)" :size="13" class="spin" />
                    <Square v-else-if="isSpeaking(`item-${idx}`)" :size="10" />
                    <Volume2 v-else :size="13" />
                  </button>

                  <button
                    type="button"
                    class="row-icon-btn slow-tag"
                    :class="{ active: isSpeaking(`item-${idx}`, true) }"
                    title="0.75x 慢速發音"
                    @click="handleSpeak(`item-${idx}`, item.text, item.lang, true)"
                  >
                    <Loader2 v-if="isLoadingSpeak(`item-${idx}`, true)" :size="11" class="spin" />
                    <span v-else>0.75x</span>
                  </button>

                  <button
                    type="button"
                    class="row-copy-btn"
                    :class="{ copied: copiedKey === `item-${idx}` }"
                    title="複製此譯詞"
                    @click="triggerCopy(`item-${idx}`, item.text)"
                  >
                    <Check v-if="copiedKey === `item-${idx}`" :size="12" />
                    <Copy v-else :size="12" />
                    <span>{{ copiedKey === `item-${idx}` ? '已複製' : '複製' }}</span>
                  </button>
                </div>
              </div>
            </div>

            <!-- Alternative Sentences -->
            <div v-if="parsed.alts.length" class="trans-alts">
              <div v-for="(alt, idx) in parsed.alts" :key="idx" class="trans-alt-box">
                <div class="alt-top">
                  <span class="alt-badge">{{ alt.note || '替代說法' }}</span>
                  <div class="alt-actions">
                    <button
                      type="button"
                      class="row-icon-btn"
                      :class="{ active: isSpeaking(`alt-${idx}`) }"
                      title="朗讀替代說法"
                      @click="handleSpeak(`alt-${idx}`, alt.text, alt.lang, false)"
                    >
                      <Loader2 v-if="isLoadingSpeak(`alt-${idx}`)" :size="12" class="spin" />
                      <Square v-else-if="isSpeaking(`alt-${idx}`)" :size="9" />
                      <Volume2 v-else :size="12" />
                    </button>
                    <button
                      type="button"
                      class="row-copy-btn"
                      :class="{ copied: copiedKey === `alt-${idx}` }"
                      title="複製替代說法"
                      @click="triggerCopy(`alt-${idx}`, alt.text)"
                    >
                      <Check v-if="copiedKey === `alt-${idx}`" :size="11" />
                      <Copy v-else :size="11" />
                      <span>{{ copiedKey === `alt-${idx}` ? '已複製' : '複製' }}</span>
                    </button>
                  </div>
                </div>
                <div class="alt-text">{{ alt.text }}</div>
              </div>
            </div>

            <!-- Notes -->
            <div v-if="renderedNotesHtml" class="trans-notes markdown-body" v-html="renderedNotesHtml" />
          </div>

          <!-- Standard Markdown View -->
          <template v-else>
            <div
              v-if="message.content"
              class="markdown-body"
              v-html="renderedHtml"
              @click="handleMarkdownClick"
            />
            <div v-if="message.streaming && !message.content" class="thinking-bar">
              <span class="pulse-dot" :style="{ background: presetAccent }" />
              <span>思考中</span>
            </div>
            <span v-else-if="message.streaming" class="stream-cursor" />
          </template>
        </div>
      </div>
    </template>
  </div>
</template>

<style scoped>
.msg-block {
  width: 100%;
  margin-bottom: 14px;
  animation: fadeSlide 0.16s ease-out;
}

@keyframes fadeSlide {
  from {
    opacity: 0;
    transform: translateY(4px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

.msg-block.user {
  display: flex;
  justify-content: flex-end;
}

.user-pill {
  max-width: 82%;
  background: var(--bg-user-bubble);
  border: 1px solid var(--border-subtle);
  box-shadow: var(--specular);
  border-radius: 12px 12px 4px 12px;
  padding: 8px 13px;
}

.user-action-tag {
  display: inline-flex;
  align-items: center;
  padding: 1px 7px;
  margin-bottom: 4px;
  border-radius: 999px;
  background: var(--skin-accent-soft);
  color: var(--skin-accent);
  font-size: 10.5px;
  font-weight: 600;
}

.user-text {
  white-space: pre-wrap;
  word-break: break-word;
  font-size: 13.5px;
  line-height: 1.55;
  color: var(--text-primary);
}

.user-images {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-bottom: 6px;
}

.user-thumb {
  max-width: 180px;
  max-height: 120px;
  border-radius: 8px;
  border: 1px solid var(--border-subtle);
  object-fit: cover;
  display: block;
  cursor: zoom-in;
  transition: opacity 0.15s ease;
}

.user-thumb:hover {
  opacity: 0.85;
}

.assistant-card {
  width: 100%;
  padding: 10px 12px 12px;
  border-radius: 11px;
  background: var(--bg-surface);
  border: 1px solid var(--border-subtle);
  box-shadow: var(--specular);
}

.assistant-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 8px;
}

.assistant-id {
  display: inline-flex;
  align-items: center;
  gap: 7px;
}

.squircle-badge {
  width: 20px;
  height: 20px;
  border-radius: 6px;
  border: 1px solid var(--border-subtle);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.assistant-label {
  font-size: 12px;
  font-weight: 600;
  color: var(--text-secondary);
  letter-spacing: -0.01em;
}

.meta-time {
  font-family: var(--font-mono);
  font-size: 10.5px;
  color: var(--text-muted);
}

.head-actions {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  opacity: 0;
  transition: opacity 0.14s ease;
}

.assistant-card:hover .head-actions,
.head-actions.visible {
  opacity: 1;
}

.mini-action {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  background: transparent;
  border: 1px solid transparent;
  color: var(--text-secondary);
  font-size: 11px;
  padding: 2px 7px;
  border-radius: 6px;
  cursor: pointer;
  transition: all 0.14s ease;
}

.mini-action:hover {
  background: var(--bg-hover);
  border-color: var(--border-subtle);
  color: var(--text-primary);
}

.mini-action.active {
  color: var(--skin-accent);
  background: var(--skin-accent-soft);
}

.mini-action.copied {
  color: var(--success);
}

.assistant-content {
  padding-left: 27px;
}

/* ============================================================
   Structured Translation Cards
   ============================================================ */
.translation-view {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.trans-main-box {
  background: var(--bg-elevated);
  border: 1px solid var(--border-subtle);
  border-radius: 10px;
  padding: 12px 13px 10px;
}

.trans-main-text {
  font-size: 15px;
  font-weight: 500;
  line-height: 1.65;
  color: var(--text-primary);
  white-space: pre-wrap;
  word-break: break-word;
  user-select: text;
}

.trans-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-top: 10px;
  padding-top: 8px;
  border-top: 1px solid var(--border-subtle);
}

.toolbar-left,
.toolbar-right {
  display: inline-flex;
  align-items: center;
  gap: 5px;
}

.pill-btn {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  height: 26px;
  padding: 0 9px;
  border-radius: 7px;
  border: 1px solid var(--border-subtle);
  background: var(--bg-surface);
  color: var(--text-secondary);
  font-size: 11.5px;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.14s ease;
}

.pill-btn:hover {
  background: var(--bg-active);
  border-color: var(--border-strong);
  color: var(--text-primary);
}

.pill-btn.subtle {
  padding: 0 7px;
  font-family: var(--font-mono);
  font-size: 10.5px;
}

.pill-btn.active {
  color: var(--skin-accent);
  border-color: var(--skin-accent);
  background: var(--skin-accent-soft);
}

.pill-btn.primary-copy {
  background: var(--skin-accent-soft);
  border-color: transparent;
  color: var(--skin-accent);
  font-weight: 600;
}

.pill-btn.primary-copy:hover {
  border-color: var(--skin-accent);
}

.pill-btn.copied {
  color: var(--success);
  border-color: var(--success);
  background: transparent;
}

.trans-items {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.trans-item-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 9px 11px;
  border-radius: 9px;
  background: var(--bg-elevated);
  border: 1px solid var(--border-subtle);
  transition: border-color 0.14s ease;
}

.trans-item-row:hover {
  border-color: var(--border-strong);
}

.item-info {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.item-term {
  font-size: 15px;
  font-weight: 600;
  color: var(--text-primary);
  letter-spacing: 0.005em;
  user-select: text;
}

.item-note {
  font-size: 12px;
  color: var(--text-secondary);
}

.item-actions,
.alt-actions {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  flex-shrink: 0;
}

.row-icon-btn {
  height: 26px;
  min-width: 26px;
  padding: 0 6px;
  border-radius: 6px;
  border: 1px solid var(--border-subtle);
  background: var(--bg-surface);
  color: var(--text-secondary);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  transition: all 0.14s ease;
}

.row-icon-btn:hover {
  background: var(--bg-active);
  border-color: var(--border-strong);
  color: var(--text-primary);
}

.row-icon-btn.slow-tag {
  font-family: var(--font-mono);
  font-size: 10px;
  color: var(--text-muted);
}

.row-icon-btn.active {
  color: var(--skin-accent);
  border-color: var(--skin-accent);
  background: var(--skin-accent-soft);
}

.row-copy-btn {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  height: 26px;
  padding: 0 8px;
  border-radius: 6px;
  border: 1px solid var(--border-subtle);
  background: var(--bg-surface);
  color: var(--text-secondary);
  font-size: 11px;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.14s ease;
}

.row-copy-btn:hover {
  background: var(--skin-accent-soft);
  border-color: var(--skin-accent);
  color: var(--skin-accent);
}

.row-copy-btn.copied {
  color: var(--success);
  border-color: var(--success);
}

.trans-alts {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.trans-alt-box {
  padding: 9px 11px;
  border-radius: 9px;
  background: var(--bg-root);
  border: 1px solid var(--border-subtle);
}

.alt-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 5px;
}

.alt-badge {
  font-size: 11px;
  font-weight: 600;
  color: var(--text-muted);
}

.alt-text {
  font-size: 13.5px;
  color: var(--text-primary);
  line-height: 1.58;
  user-select: text;
}

.trans-notes {
  font-size: 12.5px;
  color: var(--text-secondary);
  padding: 2px 2px 0;
  line-height: 1.6;
}

.spin {
  animation: spinAnim 0.8s linear infinite;
}

@keyframes spinAnim {
  to {
    transform: rotate(360deg);
  }
}

.error-box {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  padding: 9px 11px;
  border-radius: 8px;
  background: var(--danger-soft);
  border: 1px solid rgba(255, 99, 99, 0.35);
  color: var(--danger);
  font-size: 12.5px;
  white-space: pre-wrap;
}

.thinking-bar {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  font-size: 12.5px;
  color: var(--text-muted);
  padding: 2px 0;
}

.pulse-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  animation: pulseDot 1.1s infinite ease-in-out;
}

@keyframes pulseDot {
  0%, 100% { opacity: 0.3; transform: scale(0.85); }
  50% { opacity: 1; transform: scale(1.15); }
}

.stream-cursor {
  display: inline-block;
  width: 6px;
  height: 15px;
  margin-left: 2px;
  background: var(--skin-accent);
  border-radius: 2px;
  vertical-align: text-bottom;
  animation: blinkCursor 0.85s infinite;
}

@keyframes blinkCursor {
  0%, 49% { opacity: 1; }
  50%, 100% { opacity: 0; }
}
</style>
