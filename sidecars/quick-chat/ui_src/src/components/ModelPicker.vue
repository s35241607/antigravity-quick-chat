<script setup lang="ts">
import { computed, ref } from 'vue'
import { Check, ChevronRight, RefreshCw, RotateCcw } from 'lucide-vue-next'
import { effortLabel, useModelFamilies, type ModelFamily } from '../composables/useModelFamilies'
import { engineOfModel, type ModelEngine, type ModelOption, type QuotaGroup } from '../types'
import {
  agyGroups,
  bucketLabel,
  groupPercent,
  quotaBadge,
  quotaFor,
  quotaTone,
  shortReset,
} from '../utils/quota'

/**
 * Model menu shared by the title bar and the settings dialog: engine tabs, the
 * engine's quota in one uniform card, then one row per model with a
 * thinking-effort fly-out.
 */
const props = withDefaults(
  defineProps<{
    models: ModelOption[]
    /** Selected slug; "" = follow the default model (only with `followDefault`). */
    modelValue: string
    quotaGroups: QuotaGroup[]
    /** Default model slug; when set, a "follow default" row is offered. */
    followDefault?: string
    refreshable?: boolean
    refreshing?: boolean
    /** Little vertical room: scroll the whole panel instead of only the list. */
    compact?: boolean
  }>(),
  { followDefault: undefined, refreshable: false, refreshing: false, compact: false }
)

const emit = defineEmits<{
  (e: 'select', slug: string): void
  (e: 'refresh'): void
}>()

interface EngineTab {
  id: string
  label: string
  engines: ModelEngine[]
}

const TABS: EngineTab[] = [
  { id: 'agy', label: 'Antigravity', engines: ['agy'] },
  { id: 'claude', label: 'Claude', engines: ['claude-code'] },
  { id: 'codex', label: 'Codex', engines: ['codex'] },
  { id: 'api', label: 'API', engines: ['gemini-api', 'claude-api'] },
]

const ENGINE_NAME: Record<ModelEngine, string> = {
  agy: 'Antigravity',
  'claude-code': 'Claude',
  codex: 'Codex',
  'gemini-api': 'Gemini API',
  'claude-api': 'Claude API',
}

const effectiveSlug = computed(() => props.modelValue || props.followDefault || '')
const models = computed(() => props.models)
const { families, activeFamily, activeEffort, defaultSlugFor, familyOf, effortOf } =
  useModelFamilies(models, effectiveSlug)
const following = computed(() => props.followDefault !== undefined && !props.modelValue)

const tabs = computed(() =>
  TABS.filter((t) => families.value.some((f) => t.engines.includes(f.engine)))
)
const tabOf = (engine: ModelEngine) => TABS.find((t) => t.engines.includes(engine))?.id ?? 'agy'
const tabId = ref(tabOf(activeFamily.value?.engine ?? engineOfModel(effectiveSlug.value)))
const tab = computed(() => tabs.value.find((t) => t.id === tabId.value) ?? tabs.value[0])

// ---- quota -----------------------------------------------------------------
interface QuotaSection {
  key: string
  title: string
  group: QuotaGroup | null
}

const quotaSections = computed<QuotaSection[]>(() => {
  if (!tab.value) return []
  const out: QuotaSection[] = []
  for (const engine of tab.value.engines) {
    if (!families.value.some((f) => f.engine === engine)) continue
    if (engine === 'agy') {
      const groups = agyGroups(props.quotaGroups)
      if (!groups.length) out.push({ key: 'agy', title: 'Antigravity', group: null })
      for (const g of groups) {
        const pool = g.name.replace(/\s*Models?$/i, '').replace(/\s+and\s+/i, ' / ')
        out.push({ key: `agy:${g.name}`, title: pool, group: g })
      }
    } else {
      out.push({ key: engine, title: ENGINE_NAME[engine], group: quotaFor(props.quotaGroups, engine) })
    }
  }
  return out
})

const BUCKET_ORDER = ['5h', 'weekly', 'monthly']
function sortedBuckets(g: QuotaGroup) {
  return [...g.buckets].sort(
    (a, b) => (BUCKET_ORDER.indexOf(a.window) + 9) % 9 - (BUCKET_ORDER.indexOf(b.window) + 9) % 9
  )
}

/** Badge only when it says something: a plan, "not connected" or pay-as-you-go. */
function pctColor(p: number | null): string {
  return p != null && p <= 50 ? quotaTone(p) : 'var(--text-primary)'
}

function sectionBadge(s: QuotaSection) {
  const b = quotaBadge(s.group)
  return b.text === '已連接' ? null : b
}

/** Tabs only get a dot when the engine is unusable. */
function tabOff(t: EngineTab): boolean {
  return tabDot(t) === 'var(--danger)'
}

function tabDot(t: EngineTab): string {
  const groups = t.engines.flatMap((e) =>
    e === 'agy' ? agyGroups(props.quotaGroups) : [quotaFor(props.quotaGroups, e)]
  )
  const known = groups.filter((g): g is QuotaGroup => Boolean(g))
  if (!known.length) return 'var(--text-muted)'
  if (known.every((g) => g.status === 'disconnected')) return 'var(--danger)'
  const pcts = known.map(groupPercent).filter((p): p is number => p != null)
  if (pcts.length) return quotaTone(Math.min(...pcts))
  return 'var(--skin-accent)'
}

function sectionNote(s: QuotaSection): string {
  const g = s.group
  if (!g || !g.description) return ''
  if (g.engine === undefined || g.engine === 'agy') return '' // long pool listings
  return g.description
}

// ---- model rows ------------------------------------------------------------
const AGY_POOLS: { name: string; test: RegExp }[] = [
  { name: 'Gemini', test: /^gemini/i },
  { name: 'Claude / GPT', test: /^(claude|gpt)/i },
  { name: 'Orchestrator', test: /^orchestrator/i },
]

const listGroups = computed(() => {
  if (!tab.value) return []
  const out: { key: string; name: string; families: ModelFamily[] }[] = []
  for (const engine of tab.value.engines) {
    const fams = families.value.filter((f) => f.engine === engine)
    if (!fams.length) continue
    if (engine !== 'agy') {
      out.push({ key: engine, name: ENGINE_NAME[engine], families: fams })
      continue
    }
    const rest = [...fams]
    for (const pool of AGY_POOLS) {
      const hit = rest.filter((f) => pool.test.test(f.label))
      if (hit.length) out.push({ key: `agy:${pool.name}`, name: pool.name, families: hit })
      for (const f of hit) rest.splice(rest.indexOf(f), 1)
    }
    if (rest.length) out.push({ key: 'agy:other', name: '其他', families: rest })
  }
  return out
})
const showSubheads = computed(() => listGroups.value.length > 1)

function isCurrent(f: ModelFamily): boolean {
  return !following.value && activeFamily.value?.key === f.key
}

function rowEffort(f: ModelFamily): string {
  if (activeFamily.value?.key === f.key && !following.value) return activeEffort.value
  return f.options.length > 1 ? f.defaultEffort : ''
}

const defaultLabel = computed(() => {
  const slug = props.followDefault || ''
  const fam = familyOf(slug)
  if (!fam) return slug
  const eff = effortOf(slug)
  return eff ? `${fam.label} · ${effortLabel(eff)}` : fam.label
})

// ---- effort fly-out ----------------------------------------------------------
const rootRef = ref<HTMLElement | null>(null)
const flyoutKey = ref('')
const flyoutStyle = ref<Record<string, string>>({})
const flyoutFamily = computed(() => families.value.find((f) => f.key === flyoutKey.value) ?? null)
const FLYOUT_W = 150

function openFlyout(f: ModelFamily, ev: Event) {
  const root = rootRef.value
  if (f.options.length < 2 || !root) {
    flyoutKey.value = ''
    return
  }
  const rr = root.getBoundingClientRect()
  const row = (ev.currentTarget as HTMLElement).getBoundingClientRect()
  const height = 36 + f.options.length * 30
  const left = rr.right + FLYOUT_W + 8 <= window.innerWidth ? rr.width + 4 : -FLYOUT_W - 4
  const top = Math.max(
    8 - rr.top,
    Math.min(row.top - rr.top - 6, window.innerHeight - rr.top - height - 8)
  )
  flyoutStyle.value = { left: `${left}px`, top: `${top}px`, width: `${FLYOUT_W}px` }
  flyoutKey.value = f.key
}

function isFlyoutChecked(effort: string): boolean {
  return isCurrent(flyoutFamily.value as ModelFamily) && activeEffort.value === effort
}

function pick(slug: string) {
  flyoutKey.value = ''
  emit('select', slug)
}

function pickFamily(f: ModelFamily) {
  pick(following.value ? (f.options.find((o) => o.effort === f.defaultEffort) ?? f.options[0]).slug : defaultSlugFor(f))
}
</script>

<template>
  <div ref="rootRef" class="mp" :class="{ compact }" @click.stop @mouseleave="flyoutKey = ''">
    <div class="mp-body" @scroll.passive="flyoutKey = ''">
    <div class="mp-head" @mouseenter="flyoutKey = ''">
      <button
        v-if="followDefault !== undefined"
        type="button"
        class="mp-row mp-follow"
        :class="{ selected: following }"
        @click="pick('')"
      >
        <RotateCcw :size="12" class="mp-follow-icon" />
        <span class="mp-row-name">跟隨預設</span>
        <span class="mp-row-effort">{{ defaultLabel }}</span>
        <span class="mp-row-end"><Check v-if="following" :size="13" class="mp-check" /></span>
      </button>

      <div class="mp-tabs" role="tablist">
        <button
          v-for="t in tabs"
          :key="t.id"
          type="button"
          role="tab"
          class="mp-tab"
          :class="{ active: tab?.id === t.id }"
          :aria-selected="tab?.id === t.id"
          @click="tabId = t.id"
        >
          <span>{{ t.label }}</span>
          <span v-if="tabOff(t)" class="mp-dot" title="未連接" />
        </button>
      </div>

      <div class="mp-card">
        <div class="mp-card-head">
          <span>使用額度</span>
          <button
            v-if="refreshable"
            type="button"
            class="mp-refresh"
            :disabled="refreshing"
            title="重新整理額度"
            @click.stop="emit('refresh')"
          >
            <RefreshCw :size="12" :class="{ spin: refreshing }" />
          </button>
        </div>
        <div v-for="s in quotaSections" :key="s.key" class="mp-sec">
          <div class="mp-sec-head">
            <span class="mp-sec-title">{{ s.title }}</span>
            <span v-if="sectionBadge(s)" class="mp-badge" :class="sectionBadge(s)!.tone">
              {{ sectionBadge(s)!.text }}
            </span>
          </div>
          <template v-if="s.group && s.group.status !== 'disconnected'">
            <div v-for="b in sortedBuckets(s.group)" :key="b.id" class="mp-bar-row">
              <span class="mp-bar-label">{{ bucketLabel(b) }}</span>
              <span class="mp-track">
                <span class="mp-fill" :style="{ width: `${b.percent ?? 0}%`, background: quotaTone(b.percent) }" />
              </span>
              <span class="mp-bar-pct" :style="{ color: pctColor(b.percent) }">{{ b.percent ?? '--' }}%</span>
              <span class="mp-bar-reset">{{ b.resetTime ? shortReset(b.resetTime) : '未使用' }}</span>
            </div>
          </template>
          <div v-if="sectionNote(s)" class="mp-note">{{ sectionNote(s) }}</div>
        </div>
      </div>
    </div>

    <div class="mp-list" @scroll.passive="flyoutKey = ''">
      <template v-for="g in listGroups" :key="g.key">
        <div v-if="showSubheads" class="mp-subhead" @mouseenter="flyoutKey = ''">{{ g.name }}</div>
        <div
          v-for="f in g.families"
          :key="f.key"
          class="mp-row"
          :class="{ selected: isCurrent(f), 'flyout-open': flyoutKey === f.key }"
          role="button"
          tabindex="0"
          @click="pickFamily(f)"
          @keydown.enter.prevent="pickFamily(f)"
          @keydown.right.prevent="openFlyout(f, $event)"
          @mouseenter="openFlyout(f, $event)"
        >
          <span class="mp-row-name">{{ f.label }}</span>
          <span v-if="rowEffort(f)" class="mp-row-effort">{{ effortLabel(rowEffort(f)) }}</span>
          <span class="mp-row-end">
            <Check v-if="isCurrent(f)" :size="13" class="mp-check" />
            <ChevronRight v-if="f.options.length > 1" :size="13" class="mp-chev" />
          </span>
        </div>
      </template>
    </div>
    </div>

    <div v-if="flyoutFamily" class="mp-flyout" :style="flyoutStyle">
      <div class="mp-flyout-title">思考程度</div>
      <button
        v-for="o in flyoutFamily.options"
        :key="o.slug"
        type="button"
        class="mp-row"
        :class="{ selected: isFlyoutChecked(o.effort) }"
        @click="pick(o.slug)"
      >
        <span class="mp-row-name">{{ effortLabel(o.effort) }}</span>
        <span class="mp-row-end"><Check v-if="isFlyoutChecked(o.effort)" :size="13" class="mp-check" /></span>
      </button>
    </div>
  </div>
</template>

<style scoped>
/* Shared by the title-bar menu and the settings model fields. */
.mp {
  position: relative;
  width: min(320px, calc(100vw - 16px));
  max-height: var(--mp-max-height, min(540px, calc(100vh - 64px)));
  display: flex;
  flex-direction: column;
  border-radius: 14px;
  border: 1px solid var(--border-subtle);
  background: var(--bg-popover);
  box-shadow: var(--shadow-popover);
  color: var(--text-secondary);
  font-size: 12.5px;
  text-align: left;
}

.mp-head {
  flex: none;
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 8px 8px 6px;
  border-bottom: 1px solid var(--border-subtle);
}

/* ---- tabs ---- */
.mp-tabs {
  display: flex;
  gap: 2px;
  padding: 3px;
  border-radius: 10px;
  background: var(--bg-elevated);
}

.mp-tab {
  flex: 1 1 0;
  height: 27px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 5px;
  padding: 0 6px;
  border: none;
  border-radius: 7px;
  background: transparent;
  color: var(--text-muted);
  font-size: 12px;
  font-weight: 500;
  white-space: nowrap;
  cursor: pointer;
  transition: background 0.15s ease, color 0.15s ease;
}

.mp-tab:hover {
  color: var(--text-primary);
}

.mp-tab.active {
  background: var(--bg-popover);
  color: var(--text-primary);
  font-weight: 600;
  box-shadow: 0 1px 2px rgba(0, 0, 0, 0.25);
}

.mp-dot {
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: var(--danger);
  flex-shrink: 0;
}

/* ---- quota card ---- */
.mp-card {
  border-radius: 10px;
  background: var(--bg-elevated);
  padding: 7px 10px 9px;
}

.mp-card-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  height: 20px;
  font-size: 10.5px;
  font-weight: 600;
  letter-spacing: 0.04em;
  color: var(--text-muted);
}

.mp-refresh {
  width: 22px;
  height: 22px;
  margin-right: -6px;
  border: none;
  border-radius: 6px;
  background: transparent;
  color: var(--text-muted);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
}

.mp-refresh:hover {
  background: var(--bg-hover);
  color: var(--text-primary);
}

.mp-sec {
  padding-top: 7px;
}

.mp-sec + .mp-sec {
  margin-top: 7px;
  border-top: 1px solid var(--border-subtle);
}

.mp-sec-head {
  display: flex;
  align-items: center;
  gap: 8px;
  min-height: 18px;
  margin-bottom: 3px;
}

.mp-sec-title {
  font-size: 12px;
  font-weight: 600;
  color: var(--text-primary);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.mp-badge {
  margin-left: auto;
  padding: 0 7px;
  border-radius: 999px;
  font-size: 10.5px;
  font-weight: 600;
  line-height: 17px;
  white-space: nowrap;
  flex-shrink: 0;
  background: var(--bg-hover);
  color: var(--text-secondary);
}

.mp-badge.ok {
  background: var(--skin-accent-soft);
  color: var(--skin-accent);
}

.mp-badge.off {
  background: var(--danger-soft);
  color: var(--danger);
}

.mp-bar-row {
  display: grid;
  grid-template-columns: 40px 1fr 36px 58px;
  align-items: center;
  gap: 8px;
  height: 21px;
}

.mp-bar-label {
  font-size: 11px;
  color: var(--text-secondary);
  white-space: nowrap;
}

.mp-track {
  display: block;
  height: 5px;
  border-radius: 999px;
  background: var(--bg-hover);
  overflow: hidden;
}

.mp-fill {
  display: block;
  height: 100%;
  border-radius: inherit;
  transition: width 0.3s ease;
}

.mp-bar-pct {
  text-align: right;
  font-size: 11.5px;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
}

.mp-bar-reset {
  text-align: right;
  font-size: 10.5px;
  color: var(--text-muted);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  font-variant-numeric: tabular-nums;
}

.mp-note {
  margin-top: 2px;
  font-size: 10.5px;
  line-height: 1.5;
  color: var(--text-muted);
}

.mp-body {
  flex: 1 1 auto;
  min-height: 0;
  display: flex;
  flex-direction: column;
}

.mp.compact .mp-body {
  overflow-y: auto;
  scrollbar-width: thin;
  scrollbar-color: var(--border-subtle) transparent;
}

.mp.compact .mp-list {
  flex: none;
  overflow: visible;
}

/* ---- model list (the only scrolling part) ---- */
.mp-list {
  flex: 1 1 auto;
  min-height: 0;
  overflow-y: auto;
  padding: 4px 4px 6px 8px;
  scrollbar-gutter: stable;
  scrollbar-width: thin;
  scrollbar-color: var(--border-subtle) transparent;
}

.mp-list::-webkit-scrollbar {
  width: 8px;
}

.mp-list::-webkit-scrollbar-track {
  background: transparent;
  margin: 6px 0;
}

.mp-list::-webkit-scrollbar-thumb {
  border: 2px solid transparent;
  border-radius: 999px;
  background: var(--border-subtle) padding-box;
}

.mp-list::-webkit-scrollbar-thumb:hover {
  background: var(--text-muted) padding-box;
}

.mp-subhead {
  padding: 9px 10px 4px;
  font-size: 10.5px;
  font-weight: 600;
  letter-spacing: 0.04em;
  color: var(--text-muted);
}

.mp-subhead:first-child {
  padding-top: 4px;
}

.mp-row {
  width: 100%;
  min-height: 31px;
  display: flex;
  align-items: center;
  gap: 7px;
  padding: 0 8px 0 10px;
  border: none;
  border-radius: 8px;
  background: transparent;
  color: var(--text-secondary);
  font-size: 12.5px;
  text-align: left;
  cursor: pointer;
}

.mp-row:hover,
.mp-row.flyout-open {
  background: var(--bg-hover);
  color: var(--text-primary);
}

.mp-row.selected {
  background: var(--skin-accent-soft);
  color: var(--text-primary);
  font-weight: 600;
}

.mp-row-name {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.mp-row-effort {
  font-size: 11.5px;
  font-weight: 400;
  color: var(--text-muted);
  white-space: nowrap;
  flex-shrink: 0;
}

.mp-row-end {
  margin-left: auto;
  display: inline-flex;
  align-items: center;
  gap: 2px;
  flex-shrink: 0;
}

.mp-check {
  color: var(--skin-accent);
}

.mp-chev {
  color: var(--text-muted);
}

.mp-follow {
  border: 1px dashed var(--border-subtle);
}

.mp-follow .mp-row-effort {
  overflow: hidden;
  text-overflow: ellipsis;
  flex-shrink: 1;
  min-width: 0;
}

.mp-follow-icon {
  color: var(--text-muted);
  flex-shrink: 0;
}

/* ---- effort fly-out ---- */
.mp-flyout {
  position: absolute;
  padding: 5px;
  border-radius: 12px;
  border: 1px solid var(--border-subtle);
  background: var(--bg-popover);
  box-shadow: var(--shadow-popover);
  z-index: 2;
}

.mp-flyout-title {
  padding: 4px 10px 5px;
  font-size: 10.5px;
  font-weight: 600;
  letter-spacing: 0.04em;
  color: var(--text-muted);
}

.mp-flyout .mp-row {
  min-height: 30px;
}

.spin {
  animation: mp-spin 0.9s linear infinite;
}

@keyframes mp-spin {
  to {
    transform: rotate(360deg);
  }
}
</style>
