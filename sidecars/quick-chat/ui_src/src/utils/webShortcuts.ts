import type { SelectionAction, WebShortcut } from '../types'

export const DEFAULT_WEB_SHORTCUTS: WebShortcut[] = [
  {
    id: 'ws-google',
    keyword: 'g',
    name: 'Google 搜尋',
    urlTemplate: 'https://www.google.com/search?q={q}',
    homeUrl: 'https://www.google.com',
    autoPattern: '',
  },
]

export const COMPANY_SHORTCUT_TEMPLATES: Omit<WebShortcut, 'id'>[] = [
  {
    keyword: 'jira',
    name: '公司 Jira 工單',
    urlTemplate: 'https://jira.company.com/browse/{raw}',
    homeUrl: 'https://jira.company.com',
    autoPattern: '^[A-Z]{2,10}-\\d+$',
  },
  {
    keyword: 'cf',
    name: 'Confluence 文件',
    urlTemplate: 'https://wiki.company.com/dosearchsite.action?queryString={q}',
    homeUrl: 'https://wiki.company.com',
    autoPattern: '',
  },
  {
    keyword: 'gl',
    name: 'GitLab 搜尋',
    urlTemplate: 'https://gitlab.company.com/search?search={q}',
    homeUrl: 'https://gitlab.company.com',
    autoPattern: '',
  },
  {
    keyword: 'rm',
    name: 'Redmine 單號',
    urlTemplate: 'https://redmine.company.com/issues/{raw}',
    homeUrl: 'https://redmine.company.com',
    autoPattern: '^#\\d{4,7}$',
  },
  {
    keyword: 'docs',
    name: '內網 Swagger / API',
    urlTemplate: 'https://api.company.com/{raw}/docs',
    homeUrl: 'https://api.company.com/docs',
    autoPattern: '',
  },
  {
    keyword: 'gh',
    name: 'GitHub 搜尋',
    urlTemplate: 'https://github.com/search?q={q}',
    homeUrl: 'https://github.com',
    autoPattern: '',
  },
  {
    keyword: 'mdn',
    name: 'MDN Web Docs',
    urlTemplate: 'https://developer.mozilla.org/zh-TW/search?q={q}',
    homeUrl: 'https://developer.mozilla.org/zh-TW/',
    autoPattern: '',
  },
  {
    keyword: 'npm',
    name: 'npm 套件',
    urlTemplate: 'https://www.npmjs.com/search?q={q}',
    homeUrl: 'https://www.npmjs.com',
    autoPattern: '',
  },
  {
    keyword: 'py',
    name: 'PyPI 套件',
    urlTemplate: 'https://pypi.org/search/?q={q}',
    homeUrl: 'https://pypi.org',
    autoPattern: '',
  },
]

export const DEFAULT_SELECTION_ACTIONS: SelectionAction[] = [
  {
    id: 'act-zh2en',
    name: '中翻英',
    description: '翻成自然道地的英文（支援發音與獨立複製）',
    icon: 'languages',
    presetId: 'translate',
    outputMode: 'replace',
    prompt:
      '請將以下內容翻譯成自然道地的英文。若是單字或短片語，請使用 [ITEM lang=en-US]...[/ITEM] — 說明；若是完整句子或段落，請使用 [MAIN lang=en-US]...[/MAIN] 輸出主要譯文，可選附 [ALT lang=en-US]...[/ALT]。',
  },
  {
    id: 'act-en2zh',
    name: '英翻中',
    description: '翻成自然流暢的繁體中文（台灣用語）',
    icon: 'languages',
    presetId: 'translate',
    outputMode: 'replace',
    prompt:
      '請將以下內容翻譯成自然流暢的繁體中文（台灣用語）。若是單字或短片語，請使用 [ITEM lang=zh-TW]...[/ITEM] — 說明；若是完整句子或段落，請使用 [MAIN lang=zh-TW]...[/MAIN] 輸出主要譯文，不要加上多餘前言。',
  },
  {
    id: 'act-polish-zh',
    name: '中文潤飾',
    description: '修飾成更流暢、專業且有禮貌的職場中文',
    icon: 'feather',
    presetId: 'casual',
    outputMode: 'replace',
    prompt:
      '請幫我潤飾以下繁體中文內容，使其更通順、專業且適合公司日常溝通（如 Slack / Teams / Email），保留原本意思。請直接給出潤飾後的版本，不要加多餘前言或說明。',
  },
  {
    id: 'act-polish-en',
    name: '商務英文潤飾',
    description: '改寫為自然專業的英文訊息或郵件',
    icon: 'pen-line',
    presetId: 'translate',
    outputMode: 'replace',
    prompt:
      '請將以下英文內容潤飾成自然、道地且專業的職場英文（適合 Slack / Email / PR Review），修正文法與用字。請用 [MAIN lang=en-US]...[/MAIN] 輸出潤飾後版本。',
  },
  {
    id: 'act-summarize',
    name: '整理重點',
    description: '濃縮成清晰的繁體中文條列重點與待辦',
    icon: 'file-text',
    presetId: 'casual',
    outputMode: 'chat',
    prompt:
      '請用繁體中文將以下內容精簡整理成清晰的條列重點；若內含行動項目或決議，請另外標出「待辦事項」。',
  },
  {
    id: 'act-explain-code',
    name: '解釋 / 除錯',
    description: '解析程式碼、SQL 或報錯訊息並給出解法',
    icon: 'terminal',
    presetId: 'code',
    outputMode: 'chat',
    prompt:
      '請用繁體中文簡潔解釋以下程式碼、指令或錯誤訊息的意義與原因；若是錯誤或問題，請直接提供具體修正建議與範例。',
  },
  {
    id: 'act-auto-translate',
    name: '智慧雙向翻譯',
    description: '自動判斷語言並執行雙向翻譯',
    icon: 'sparkles',
    presetId: 'translate',
    outputMode: 'replace',
    prompt: '',
  },
]

export function deriveOriginUrl(urlTemplate: string): string {
  try {
    const sample = urlTemplate.replace(/\{q\}/g, 'test').replace(/\{raw\}/g, 'test')
    const parsed = new URL(sample)
    return parsed.origin
  } catch {
    return urlTemplate
  }
}

export function resolveShortcutUrl(shortcut: WebShortcut, rawQuery: string): string {
  const q = rawQuery.trim()
  if (!q) {
    return shortcut.homeUrl?.trim() || deriveOriginUrl(shortcut.urlTemplate)
  }
  const tpl = shortcut.urlTemplate.trim()
  const encoded = encodeURIComponent(q)
  const rawCleaned = q.startsWith('#') && tpl.includes('/issues/{raw}') ? q.slice(1) : q
  if (tpl.includes('{q}') || tpl.includes('{raw}')) {
    return tpl.replace(/\{q\}/g, encoded).replace(/\{raw\}/g, encodeURI(rawCleaned))
  }
  return tpl + encoded
}

export function matchAutoPatternShortcut(
  text: string,
  shortcuts: WebShortcut[]
): { shortcut: WebShortcut; url: string } | null {
  const trimmed = text.trim()
  if (!trimmed || trimmed.includes('\n') || trimmed.length > 120) return null
  for (const sc of shortcuts) {
    const pat = (sc.autoPattern || '').trim()
    if (!pat) continue
    try {
      const re = new RegExp(pat)
      if (re.test(trimmed)) {
        return { shortcut: sc, url: resolveShortcutUrl(sc, trimmed) }
      }
    } catch {
      // Ignore invalid user regex
    }
  }
  return null
}

export function isRawHttpUrl(text: string): boolean {
  const trimmed = text.trim()
  if (!trimmed || /\s/.test(trimmed)) return false
  try {
    const u = new URL(trimmed)
    return u.protocol === 'http:' || u.protocol === 'https:'
  } catch {
    return false
  }
}
