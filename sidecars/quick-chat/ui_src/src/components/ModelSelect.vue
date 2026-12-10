<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref } from 'vue'
import { ChevronDown } from 'lucide-vue-next'
import ModelPicker from './ModelPicker.vue'
import { effortLabel, useModelFamilies } from '../composables/useModelFamilies'
import type { ModelEngine, ModelOption, QuotaGroup } from '../types'

/** Settings-dialog model field: a select-style trigger that opens the shared picker. */
const props = defineProps<{
  modelValue: string
  models: ModelOption[]
  quotaGroups: QuotaGroup[]
  /** Default model slug; enables the "follow default" choice ("" value). */
  followDefault?: string
}>()

const emit = defineEmits<{ (e: 'update:modelValue', slug: string): void }>()

const ENGINE_CHIP: Record<ModelEngine, string> = {
  agy: 'Antigravity',
  'claude-code': 'Claude',
  codex: 'Codex',
  'gemini-api': 'Gemini API',
  'claude-api': 'Claude API',
}

const open = ref(false)
const triggerRef = ref<HTMLElement | null>(null)
const popRef = ref<HTMLElement | null>(null)
const popStyle = ref<Record<string, string>>({})
const compact = ref(false)

const effective = computed(() => props.modelValue || props.followDefault || '')
const { familyOf, effortOf } = useModelFamilies(
  computed(() => props.models),
  effective
)

const display = computed(() => {
  const fam = familyOf(effective.value)
  const name = fam?.label ?? effective.value
  const effort = fam ? effortOf(effective.value) : ''
  return {
    prefix: props.followDefault !== undefined && !props.modelValue ? '跟隨預設 · ' : '',
    name,
    effort: effort ? effortLabel(effort) : '',
    engine: fam ? ENGINE_CHIP[fam.engine] : '',
  }
})

function place() {
  const el = triggerRef.value
  if (!el) return
  const r = el.getBoundingClientRect()
  const below = window.innerHeight - r.bottom - 12
  const above = r.top - 12
  const style: Record<string, string> = {
    left: `${Math.max(8, Math.min(r.left, window.innerWidth - 330))}px`,
  }
  compact.value = Math.max(below, above) < 480
  if (below >= 380 || below >= above) {
    style.top = `${r.bottom + 5}px`
    style['--mp-max-height'] = `${Math.min(540, below)}px`
  } else {
    style.bottom = `${window.innerHeight - r.top + 5}px`
    style['--mp-max-height'] = `${Math.min(540, above)}px`
  }
  popStyle.value = style
}

async function toggle() {
  open.value = !open.value
  if (open.value) {
    place()
    await nextTick()
  }
}

function pick(slug: string) {
  emit('update:modelValue', slug)
  open.value = false
}

function onDown(e: MouseEvent) {
  if (!open.value) return
  const t = e.target as Node
  if (triggerRef.value?.contains(t) || popRef.value?.contains(t)) return
  open.value = false
}

function onScroll(e: Event) {
  if (open.value && !popRef.value?.contains(e.target as Node)) open.value = false
}

onMounted(() => {
  window.addEventListener('mousedown', onDown, true)
  window.addEventListener('scroll', onScroll, true)
  window.addEventListener('resize', onScroll)
})
onUnmounted(() => {
  window.removeEventListener('mousedown', onDown, true)
  window.removeEventListener('scroll', onScroll, true)
  window.removeEventListener('resize', onScroll)
})
</script>

<template>
  <button
    ref="triggerRef"
    type="button"
    class="msel"
    :class="{ open }"
    @click.stop="toggle"
  >
    <span class="msel-name">{{ display.prefix }}{{ display.name }}</span>
    <span v-if="display.effort" class="msel-effort">{{ display.effort }}</span>
    <span v-if="display.engine" class="msel-engine">{{ display.engine }}</span>
    <ChevronDown :size="13" class="msel-chev" />
  </button>
  <Teleport to="body">
    <div v-if="open" ref="popRef" class="msel-pop" :style="popStyle">
      <ModelPicker
        :models="models"
        :model-value="modelValue"
        :quota-groups="quotaGroups"
        :follow-default="followDefault"
        :compact="compact"
        @select="pick"
      />
    </div>
  </Teleport>
</template>

<style scoped>
.msel {
  width: 100%;
  height: 34px;
  display: flex;
  align-items: center;
  gap: 7px;
  padding: 0 10px;
  border-radius: 8px;
  border: 1px solid var(--border-subtle);
  background: var(--bg-elevated);
  color: var(--text-primary);
  font-size: 12.5px;
  text-align: left;
  cursor: pointer;
  transition: border-color 0.14s ease;
}

.msel:hover,
.msel.open {
  border-color: var(--skin-composer-focus);
}

.msel-name {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.msel-effort {
  font-size: 11.5px;
  color: var(--text-muted);
  white-space: nowrap;
  flex-shrink: 0;
}

.msel-engine {
  margin-left: auto;
  padding: 0 7px;
  border-radius: 999px;
  background: var(--skin-accent-soft);
  color: var(--skin-accent);
  font-size: 10.5px;
  font-weight: 600;
  line-height: 17px;
  white-space: nowrap;
  flex-shrink: 0;
}

.msel-chev {
  color: var(--text-muted);
  flex-shrink: 0;
  transition: transform 0.14s ease;
}

.msel-effort + .msel-chev,
.msel-name + .msel-chev {
  margin-left: auto;
}

.msel.open .msel-chev {
  transform: rotate(180deg);
  color: var(--skin-accent);
}

.msel-pop {
  position: fixed;
  z-index: 3000;
}
</style>
