import { describe, expect, it } from 'vitest'
import {
  defaultSelection,
  foldCase,
  frecencyBonus,
  matchWindow,
  mergeRanges,
  rankWindows,
  splitByRanges,
  tokenize,
  wordStarts,
} from '../windowMatch'

const W = (title: string, exe: string, extra: Record<string, unknown> = {}) => ({ title, exe, ...extra })

const windows = [
  W('README.md - quick-chat - Visual Studio Code', 'Code.exe', { current: true }),
  W('GitHub - Pull requests - Google Chrome', 'chrome.exe'),
  W('未命名 - 記事本', 'Notepad.exe'),
  W('下載', 'explorer.exe'),
  W('Discord', 'Discord.exe'),
]

const titles = (q: string) => rankWindows(windows, q, 0).map((r) => r.win.title)

describe('tokenize / foldCase', () => {
  it('lowercases, splits on spaces and drops repeats', () => {
    expect(tokenize('  Chrome   GIT chrome ')).toEqual(['chrome', 'git'])
    expect(tokenize('')).toEqual([])
  })

  it('keeps indexes aligned with the original title', () => {
    const t = 'İstanbul ABC'
    expect(foldCase(t)).toHaveLength(t.length)
    expect(foldCase('ABC')).toBe('abc')
  })
})

describe('wordStarts', () => {
  it('finds separators, camelCase humps, digits and CJK runs', () => {
    expect(wordStarts('Visual Studio Code')).toEqual([0, 7, 14])
    expect(wordStarts('quickChat-v2')).toEqual([0, 5, 10, 11])
    expect(wordStarts('未命名 - 記事本')).toEqual([0, 6])
    expect(wordStarts('PDF檔案')).toEqual([0, 3])
  })
})

describe('matchWindow', () => {
  it('matches title prefixes, word starts and initials', () => {
    expect(matchWindow(['readme'], windows[0])?.titleRanges).toEqual([[0, 6]])
    expect(matchWindow(['studio'], windows[0])?.titleRanges).toEqual([[32, 38]])
    // v-s-c: the initials of Visual Studio Code
    expect(matchWindow(['vsc'], windows[0])?.titleRanges).toEqual([
      [25, 26],
      [32, 33],
      [39, 40],
    ])
  })

  it('matches the program name without highlighting the title', () => {
    const m = matchWindow(['notepad'], windows[2])
    expect(m?.exeHit).toBe(true)
    expect(m?.titleRanges).toEqual([])
  })

  it('matches Chinese text as a substring', () => {
    expect(matchWindow(['記事'], windows[2])?.titleRanges).toEqual([[6, 8]])
    expect(matchWindow(['事本'], windows[2])?.titleRanges).toEqual([[7, 9]])
  })

  it('needs every token to match', () => {
    expect(matchWindow(['chrome', 'pull'], windows[1])).not.toBeNull()
    expect(matchWindow(['chrome', 'zzz'], windows[1])).toBeNull()
  })

  it('falls back to an in-order subsequence', () => {
    const m = matchWindow(['dscd'], windows[4])
    expect(m?.titleRanges).toEqual([
      [0, 1],
      [2, 4],
      [6, 7],
    ])
    expect(matchWindow(['dcs'], windows[4])).toBeNull()
  })
})

describe('rankWindows', () => {
  it('keeps the host order when the query is empty', () => {
    expect(titles('')).toEqual(windows.map((w) => w.title))
  })

  it('puts the better match first', () => {
    expect(titles('d')[0]).toBe('Discord') // title prefix beats word starts elsewhere
    expect(titles('code')[0]).toContain('Visual Studio Code')
    expect(titles('下載')).toEqual(['下載'])
    expect(titles('chrome git')).toEqual(['GitHub - Pull requests - Google Chrome'])
  })

  it('lets usage break ties but not beat a clearly better match', () => {
    const tied = [W('Inbox - Mail', 'a.exe'), W('Inbox - Notes', 'b.exe', { uses: 30, lastUsed: 100 })]
    expect(rankWindows(tied, 'inbox', 200).map((r) => r.win.exe)).toEqual(['b.exe', 'a.exe'])
    const unequal = [W('Mail inbox', 'a.exe'), W('Notes', 'myinbox.exe', { uses: 1000, lastUsed: 100 })]
    // word start (85) vs program substring (45 + at most 12)
    expect(rankWindows(unequal, 'inbox', 200)[0].win.exe).toBe('a.exe')
  })

  it('scores frecency by count and recency, capped', () => {
    expect(frecencyBonus(W('x', 'x.exe'), 0)).toBe(0)
    const busy = W('x', 'x.exe', { uses: 1_000_000, lastUsed: 0 })
    expect(frecencyBonus(busy, 10)).toBe(12)
    expect(frecencyBonus(busy, 30 * 86400)).toBe(3)
  })
})

describe('defaultSelection', () => {
  it('skips the window the user came from when nothing is typed', () => {
    expect(defaultSelection(rankWindows(windows, ''), '')).toBe(1)
    expect(defaultSelection(rankWindows(windows, 'readme'), 'readme')).toBe(0)
    expect(defaultSelection([], '')).toBe(0)
  })
})

describe('splitByRanges / mergeRanges', () => {
  it('cuts the title into plain and highlighted text', () => {
    expect(splitByRanges('Visual Studio Code', [[0, 1], [7, 8], [14, 15]])).toEqual([
      { text: 'V', hit: true },
      { text: 'isual ', hit: false },
      { text: 'S', hit: true },
      { text: 'tudio ', hit: false },
      { text: 'C', hit: true },
      { text: 'ode', hit: false },
    ])
    expect(splitByRanges('abc', [])).toEqual([{ text: 'abc', hit: false }])
    expect(splitByRanges('', [])).toEqual([{ text: '', hit: false }])
  })

  it('merges touching and overlapping spans and ignores ones past the end', () => {
    expect(mergeRanges([[4, 6], [0, 2], [2, 3], [5, 8]])).toEqual([
      [0, 3],
      [4, 8],
    ])
    expect(splitByRanges('ab', [[1, 9]])).toEqual([
      { text: 'a', hit: false },
      { text: 'b', hit: true },
    ])
  })
})
