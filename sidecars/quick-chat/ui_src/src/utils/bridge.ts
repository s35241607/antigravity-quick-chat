import type { PyWebViewApi } from '../types'

type ApiFn<K extends keyof PyWebViewApi> = Extract<NonNullable<PyWebViewApi[K]>, (...args: never[]) => unknown>

let reportError: (message: string) => void = () => {}

/** Where bridge failures are reported (App.vue wires its toast here). */
export function onBridgeError(handler: (message: string) => void) {
  reportError = handler
}

/** True inside the pywebview host; false in the browser dev preview. */
export function hasBridge(): boolean {
  return Boolean(window.pywebview?.api)
}

/**
 * Call a Python JsApi method. Returns `null` when there is no bridge (browser preview),
 * the method is missing, or the call threw — the failure is logged and reported once
 * through `onBridgeError`, so callers never leak an unhandled rejection.
 */
export async function callApi<K extends keyof PyWebViewApi>(
  name: K,
  ...args: Parameters<ApiFn<K>>
): Promise<Awaited<ReturnType<ApiFn<K>>> | null> {
  const fn = window.pywebview?.api?.[name] as ((...a: unknown[]) => unknown) | undefined
  if (typeof fn !== 'function') return null
  try {
    return (await fn(...args)) as Awaited<ReturnType<ApiFn<K>>>
  } catch (err) {
    console.error(`pywebview.api.${String(name)} failed`, err)
    reportError('與主程式通訊失敗，請再試一次')
    return null
  }
}
