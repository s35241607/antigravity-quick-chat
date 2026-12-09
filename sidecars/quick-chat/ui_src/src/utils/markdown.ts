import { Marked } from 'marked'
import hljs from 'highlight.js'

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
      let highlighted = ''
      if (language && hljs.getLanguage(language)) {
        try {
          highlighted = hljs.highlight(text, { language }).value
        } catch {
          highlighted = escapeHtml(text)
        }
      } else {
        try {
          highlighted = hljs.highlightAuto(text).value
        } catch {
          highlighted = escapeHtml(text)
        }
      }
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
    link({ href, title, text }: { href: string; title?: string | null; text: string }) {
      const safeHref = /^(https?:|mailto:)/i.test(href) ? escapeHtml(href) : '#'
      const titleAttr = title ? ` title="${escapeHtml(title)}"` : ''
      return `<a href="${safeHref}" target="_blank" rel="noopener noreferrer"${titleAttr}>${text}</a>`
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
