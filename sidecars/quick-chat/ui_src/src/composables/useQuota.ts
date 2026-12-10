import { computed, ref, type Ref } from 'vue'
import { engineOfModel, type QuotaGroup } from '../types'
import { formatResetTime, headlinePercent, quotaFor, quotaTone } from '../utils/quota'

/** Quota of every engine, plus the group that applies to the active model. */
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

  const activeQuotaGroup = computed<QuotaGroup | null>(() =>
    quotaFor(quotaGroups.value, engineOfModel(activeModelSlug.value), activeModelSlug.value)
  )
  const activeQuotaPercent = computed<number | null>(() => headlinePercent(activeQuotaGroup.value))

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
