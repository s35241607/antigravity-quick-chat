import { computed, ref, type Ref } from 'vue'
import type { QuotaGroup } from '../types'

/** Antigravity quota (5h / weekly buckets) for the header meter. */
export function useQuota(activeModelSlug: Ref<string>) {
  const quotaGroups = ref<QuotaGroup[]>([])
  const refreshingQuota = ref(false)
  let lastFetchAt = 0

  function setQuota(groups: QuotaGroup[]) {
    quotaGroups.value = groups
    lastFetchAt = Date.now()
  }

  /** Milliseconds since the quota was last refreshed. */
  function quotaAgeMs(): number {
    return Date.now() - lastFetchAt
  }

  const activeQuotaGroup = computed<QuotaGroup | null>(() => {
    if (!quotaGroups.value.length) return null
    const isClaude = activeModelSlug.value.toLowerCase().includes('claude')
    return (
      quotaGroups.value.find((g) =>
        isClaude ? /claude|gpt/i.test(g.name) : /gemini/i.test(g.name)
      ) || quotaGroups.value[0]
    )
  })

  const activeQuotaPercent = computed<number | null>(() => {
    const grp = activeQuotaGroup.value
    if (!grp) return null
    const fiveH = grp.buckets.find((b) => b.window === '5h')
    const weekly = grp.buckets.find((b) => b.window === 'weekly')
    if (fiveH?.percent != null && weekly?.percent != null) {
      return Math.min(fiveH.percent, weekly.percent)
    }
    return fiveH?.percent ?? weekly?.percent ?? null
  })

  function quotaTone(pct: number | null): string {
    if (pct == null) return 'var(--skin-accent)'
    if (pct <= 20) return 'var(--danger)'
    if (pct <= 50) return 'var(--warning)'
    return 'var(--success)'
  }

  function formatResetTime(iso: string): string {
    if (!iso || iso.startsWith('1970-')) return '未開始消耗'
    try {
      const dt = new Date(iso)
      const now = Date.now()
      const diffMs = dt.getTime() - now
      if (diffMs <= 0) return '即將重置'
      const mins = Math.round(diffMs / 60000)
      if (mins < 60) return `${mins} 分後重置`
      const hrs = Math.floor(mins / 60)
      const remM = mins % 60
      if (hrs < 24) return `${hrs}h ${remM}m 後重置`
      const days = Math.floor(hrs / 24)
      return `${days} 天 ${hrs % 24}h 後重置`
    } catch {
      return ''
    }
  }

  async function handleRefreshQuota() {
    if (!window.pywebview?.api?.refresh_quota || refreshingQuota.value) return
    refreshingQuota.value = true
    try {
      const groups = await window.pywebview.api.refresh_quota()
      if (groups && groups.length) setQuota(groups)
    } finally {
      refreshingQuota.value = false
    }
  }

  return {
    quotaGroups,
    refreshingQuota,
    activeQuotaGroup,
    activeQuotaPercent,
    quotaTone,
    formatResetTime,
    handleRefreshQuota,
    setQuota,
    quotaAgeMs,
  }
}
