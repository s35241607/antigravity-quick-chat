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
            <button type="button" class="code-copy-btn" data-code="${encodedRaw}">複製</button>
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
