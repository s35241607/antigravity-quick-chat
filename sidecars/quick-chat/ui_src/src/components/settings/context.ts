import { inject, provide, type ComputedRef, type InjectionKey, type Ref } from 'vue'
import type { AppSettings, ExternalPluginMeta, ModelOption, QuotaGroup, ThemeSkin } from '../../types'
import type { SelectOption } from '../CustomSelect.vue'

/**
 * State shared by the settings modal shell and its tab panes. The shell owns the
 * editable `draft` (saved or discarded as a whole); every pane edits it in place.
 */
export interface SettingsContext {
  draft: Ref<AppSettings>
  models: ComputedRef<ModelOption[]>
  quotaGroups: ComputedRef<QuotaGroup[]>
  engineIcons: ComputedRef<Record<string, string>>
  refreshingQuota: ComputedRef<boolean>
  externalPlugins: ComputedRef<ExternalPluginMeta[]>
  pluginsDir: ComputedRef<string>
  hotkeyError: ComputedRef<string | null>
  translateHotkeyError: ComputedRef<string | null>
  /** Presets offered as the target of slash plugins and selection actions. */
  actionPresetOptions: ComputedRef<SelectOption[]>
  /** Bumps on every click inside the modal so panes can close their pop-up menus. */
  menuCloseTick: Ref<number>
  previewTheme: (skin: ThemeSkin) => void
  previewZoom: (zoom: number, scaleWindow: boolean) => void
  reloadPlugins: () => void
  refreshQuota: () => void
}

const SETTINGS_CONTEXT: InjectionKey<SettingsContext> = Symbol('settings-context')

export function provideSettingsContext(ctx: SettingsContext): void {
  provide(SETTINGS_CONTEXT, ctx)
}

export function useSettingsContext(): SettingsContext {
  const ctx = inject(SETTINGS_CONTEXT)
  if (!ctx) throw new Error('Settings panes must be rendered inside SettingsModal')
  return ctx
}
