import { Marked } from 'marked'
// The "common" build (~37 languages) keeps the single-file bundle ~half the size of
// the full 190-language import and makes highlightAuto far cheaper while streaming.
import hljs from 'highlight.js/lib/common'

function escapeHtml(str: string): string {
  return str
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;')
}

// Inline Lucide icons (12px) for the code-block copy button, which is rendered as an
// HTML string and so can't use the Vue icon components.
const SVG_ATTRS =
  'xmlns="http://www.w3.org/2000/svg" width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"'
export const COPY_ICON = `<svg ${SVG_ATTRS}><rect width="14" height="14" x="8" y="8" rx="2" ry="2"/><path d="M4 16c-1.1 0-2-.9-2-2V4c0-1.1.9-2 2-2h10c1.1 0 2 .9 2 2"/></svg>`
export const CHECK_ICON = `<svg ${SVG_ATTRS}><path d="M20 6 9 17l-5-5"/></svg>`

// A streaming reply re-renders its whole markdown every frame; caching by content means
// only the block still being written is re-highlighted.
const highlightCache = new Map<string, string>()

function highlight(text: string, language: string): string {
  const key = `${language}\0${text}`
  const hit = highlightCache.get(key)
  if (hit !== undefined) return hit
  let html: string
  try {
    html =
      language && hljs.getLanguage(language)
        ? hljs.highlight(text, { language }).value
        : hljs.highlightAuto(text).value
  } catch {
    html = escapeHtml(text)
  }
  if (highlightCache.size >= 200) highlightCache.clear()
  highlightCache.set(key, html)
  return html
}

const marked = new Marked({
  gfm: true,
  breaks: true,
})

marked.use({
  renderer: {
    // Prevent raw HTML injection (XSS -> pywebview bridge hardening)
    html({ text }: { text: string }) {
      return escapeHtml(text)
    },
    image({ text }: { href: string; title?: string | null; text: string }) {
      return escapeHtml(text || '[image]')
    },
    code({ text, lang }: { text: string; lang?: string }) {
      const language = (lang || '').trim().split(/\s+/)[0]
      const highlighted = highlight(text, language)
      const displayLang = escapeHtml(language || 'text')
      const encodedRaw = encodeURIComponent(text)
      return `
        <div class="code-block">
          <div class="code-block-header">
            <span class="code-lang">${displayLang}</span>
            <button type="button" class="code-copy-btn act-btn ghost" title="複製程式碼" data-code="${encodedRaw}">${COPY_ICON}<span class="act-label">複製</span></button>
          </div>
          <pre><code class="hljs">${highlighted}</code></pre>
        </div>
      `
    },
    // `tokens` are rendered through this same hardened renderer; the raw `text` field is
    // unescaped markdown source and must never be interpolated (XSS via link labels).
    link(
      this: { parser: { parseInline(tokens: unknown[]): string } },
      { href, title, tokens }: { href: string; title?: string | null; tokens: unknown[] }
    ) {
      const safeHref = /^https?:/i.test(href) ? escapeHtml(href) : '#'
      const titleAttr = title ? ` title="${escapeHtml(title)}"` : ''
      return `<a href="${safeHref}" target="_blank" rel="noopener noreferrer"${titleAttr}>${this.parser.parseInline(tokens)}</a>`
    },
  },
})

export function renderMarkdown(raw: string): string {
  if (!raw) return ''
  try {
    return marked.parse(raw) as string
  } catch {
    return `<p>${escapeHtml(raw)}</p>`
  }
}
