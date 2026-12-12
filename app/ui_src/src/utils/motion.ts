import type { MotionLevel, ThemeSkin } from '../types'

/**
 * The level the UI actually runs at: the system "reduce motion" preference and the
 * high-contrast theme lower the user's choice to 'reduced', never raise it.
 */
export function resolveMotion(
  level: MotionLevel | string | undefined,
  theme: string,
  systemReduced: boolean
): MotionLevel {
  if (level === 'off') return 'off'
  if (level === 'reduced' || systemReduced || theme === 'contrast') return 'reduced'
  return 'full'
}

/** The first `n` UTF-16 units of `text`, never ending in the middle of a surrogate pair. */
export function takeChars(text: string, n: number): string {
  if (n >= text.length) return text
  if (n <= 0) return ''
  const last = text.charCodeAt(n - 1)
  return text.slice(0, last >= 0xd800 && last <= 0xdbff ? n + 1 : n)
}

/** Minimum time between two reveal steps: about 30 renders a second, like plain coalescing. */
export const REVEAL_INTERVAL_MS = 30

/**
 * How many characters of a streamed backlog to show in the next step: a share of what is
 * left, so a large chunk eases out (about half a second for a few thousand characters)
 * and a trickle of tokens types out with little lag.
 */
export function revealStep(backlog: number): number {
  return Math.min(backlog, Math.max(3, Math.ceil(backlog * 0.3)))
}

/** The background effect a theme gets when ambient effects are on (ThemeAmbience.vue). */
export type AmbienceKind = 'aurora' | 'petals' | 'scanlines' | 'neon' | 'stars' | 'breathe'

/** null: the theme stays still (contrast is about legibility, not mood). */
export function ambienceKind(theme: ThemeSkin | string): AmbienceKind | null {
  switch (theme) {
    case 'aurora':
      return 'aurora'
    case 'sakura-night':
    case 'sakura-light':
      return 'petals'
    case 'terminal':
      return 'scanlines'
    case 'cyberpunk':
      return 'neon'
    case 'midnight':
    case 'oled':
      return 'stars'
    case 'contrast':
      return null
    default:
      return 'breathe'
  }
}

/** Ambient effects run only when switched on and the UI runs at full motion. */
export function ambienceEnabled(setting: unknown, motion: MotionLevel): boolean {
  return setting === true && motion === 'full'
}
