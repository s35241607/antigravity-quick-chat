import { describe, expect, it } from 'vitest'
import { ambienceEnabled, ambienceKind, resolveMotion, revealStep, takeChars } from '../motion'
import { THEME_SKINS } from '../../types'

describe('resolveMotion', () => {
  it('keeps the chosen level when nothing lowers it', () => {
    expect(resolveMotion('full', 'midnight', false)).toBe('full')
    expect(resolveMotion('reduced', 'midnight', false)).toBe('reduced')
    expect(resolveMotion('off', 'midnight', false)).toBe('off')
  })

  it('lowers full to reduced for the system preference and the contrast theme', () => {
    expect(resolveMotion('full', 'midnight', true)).toBe('reduced')
    expect(resolveMotion('full', 'contrast', false)).toBe('reduced')
  })

  it('never raises off', () => {
    expect(resolveMotion('off', 'contrast', true)).toBe('off')
  })

  it('treats an unknown value as full', () => {
    expect(resolveMotion(undefined, 'midnight', false)).toBe('full')
    expect(resolveMotion('wild', 'midnight', false)).toBe('full')
  })
})

describe('takeChars', () => {
  it('cuts plain text at n', () => {
    expect(takeChars('hello', 2)).toBe('he')
    expect(takeChars('翻譯結果', 3)).toBe('翻譯結')
  })

  it('returns everything or nothing at the bounds', () => {
    expect(takeChars('abc', 10)).toBe('abc')
    expect(takeChars('abc', 0)).toBe('')
  })

  it('never splits a surrogate pair', () => {
    const text = 'a😀b'
    expect(takeChars(text, 2)).toBe('a😀')
    expect(takeChars(text, 3)).toBe('a😀')
  })
})

describe('revealStep', () => {
  it('shows small backlogs in a few steps', () => {
    expect(revealStep(1)).toBe(1)
    expect(revealStep(3)).toBe(3)
    expect(revealStep(5)).toBe(3)
  })

  it('takes about a third of a large backlog', () => {
    expect(revealStep(100)).toBe(30)
    expect(revealStep(1001)).toBe(301)
  })

  it('drains a large chunk in a bounded number of steps', () => {
    let backlog = 10000
    let steps = 0
    while (backlog > 0) {
      backlog -= revealStep(backlog)
      steps++
    }
    // At ~30 steps a second this is well under a second.
    expect(steps).toBeLessThan(30)
  })
})

describe('ambienceKind', () => {
  it('gives the signature themes their own effect', () => {
    expect(ambienceKind('aurora')).toBe('aurora')
    expect(ambienceKind('sakura-night')).toBe('petals')
    expect(ambienceKind('sakura-light')).toBe('petals')
    expect(ambienceKind('terminal')).toBe('scanlines')
    expect(ambienceKind('cyberpunk')).toBe('neon')
    expect(ambienceKind('midnight')).toBe('stars')
    expect(ambienceKind('oled')).toBe('stars')
  })

  it('keeps the contrast theme still and lets every other theme breathe', () => {
    expect(ambienceKind('contrast')).toBeNull()
    for (const skin of THEME_SKINS) {
      if (skin.id === 'contrast') continue
      expect(ambienceKind(skin.id)).not.toBeNull()
    }
    expect(ambienceKind('matcha')).toBe('breathe')
    expect(ambienceKind('paper')).toBe('breathe')
  })
})

describe('ambienceEnabled', () => {
  it('needs the switch on and full motion', () => {
    expect(ambienceEnabled(true, 'full')).toBe(true)
    expect(ambienceEnabled(true, 'reduced')).toBe(false)
    expect(ambienceEnabled(true, 'off')).toBe(false)
    expect(ambienceEnabled(false, 'full')).toBe(false)
    expect(ambienceEnabled('true', 'full')).toBe(false)
    expect(ambienceEnabled(undefined, 'full')).toBe(false)
  })
})
