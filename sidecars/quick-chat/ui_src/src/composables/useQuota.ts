import { ref } from 'vue'
import type { QuotaGroup } from '../types'

/** Quota of every engine; ModelSelect picks the group that applies to its model. */
export function useQuota() {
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

  async function handleRefreshQuota() {
    if (!window.pywebview?.api?.refresh_quota || refreshingQuota.value) return
    refreshingQuota.value = true
    try {
      const groups = await window.pywebview.api.refresh_quota()
      if (groups && groups.length) setQuota(groups)
    } catch (err) {
      console.error('refresh_quota failed', err)
    } finally {
      refreshingQuota.value = false
    }
  }

  return {
    quotaGroups,
    refreshingQuota,
    handleRefreshQuota,
    setQuota,
    quotaAgeMs,
  }
}
