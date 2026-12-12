import { describe, expect, it } from 'vitest'
import { renderMarkdown } from '../markdown'

describe('renderMarkdown XSS hardening', () => {
  it('escapes raw HTML blocks and inline HTML', () => {
    const html = renderMarkdown('<script>alert(1)</script>\n\nhi <img src=x onerror=alert(1)>')
    expect(html).not.toMatch(/<script/i)
    expect(html).not.toMatch(/<img[^>]*onerror/i)
  })

  it('neutralizes javascript: and data: links', () => {
    for (const href of ['javascript:alert(1)', 'JaVaScRiPt:alert(1)', 'data:text/html,<b>x</b>']) {
      const html = renderMarkdown(`[x](${href})`)
      expect(html).not.toMatch(/href="(?:javascript|data):/i)
    }
  })

  it('keeps http(s) links', () => {
    expect(renderMarkdown('[ok](https://example.com)')).toContain('href="https://example.com"')
  })

  it('escapes HTML inside link labels', () => {
    const html = renderMarkdown('[<img src=x onerror=alert(1)>](https://example.com)')
    expect(html).not.toMatch(/<img/i)
  })

  it('never emits images from markdown', () => {
    expect(renderMarkdown('![x](https://example.com/a.png)')).not.toMatch(/<img/i)
  })
})
