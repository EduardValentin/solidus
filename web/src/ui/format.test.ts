import { describe, expect, it, vi } from 'vitest'

import { age, growthWords, shortFigure } from './format.ts'

describe('format', () => {
  it('shortens a figure by its unit', () => {
    expect(shortFigure(46_398_000_000, 'USD')).toBe('$46.4B')
    expect(shortFigure(684_000_000, 'USD')).toBe('$684M')
    expect(shortFigure(684_200, 'USD')).toBe('$684K')
    expect(shortFigure(512, 'USD')).toBe('$512')
    expect(shortFigure(999_600_000, 'USD')).toBe('$1.0B')
    expect(shortFigure(999_600, 'USD')).toBe('$1M')
    expect(shortFigure(-1_200_000_000, 'USD')).toBe('-$1.2B')
    expect(shortFigure(2.1, 'USD per share')).toBe('$2.10')
    expect(shortFigure(-0.5, 'USD per share')).toBe('-$0.50')
    expect(shortFigure(42.86, 'percent')).toBe('42.9%')
    expect(shortFigure(46, 'percent')).toBe('46.0%')
  })

  it('words a rise, a fall and no change', () => {
    expect(growthWords(0.2)).toBe('Up 0.2%')
    expect(growthWords(-3.4)).toBe('Down 3.4%')
    expect(growthWords(0.04)).toBe('No change')
    expect(growthWords(-0.04)).toBe('No change')
  })

  it('words the age of a moment', () => {
    vi.useFakeTimers({ now: new Date('2026-12-25T12:00:00Z') })

    expect(age('2026-12-25T11:59:30+00:00')).toBe('just now')
    expect(age('2026-12-25T11:55:00+00:00')).toBe('5m ago')
    expect(age('2026-12-25T09:00:00+00:00')).toBe('3h ago')
    expect(age('2026-12-23T11:00:00+00:00')).toBe('2d ago')
  })
})
