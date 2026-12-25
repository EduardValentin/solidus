import { describe, expect, it, vi } from 'vitest'

import { age, axisTick, changeWords, growthWords, shortFigure } from './format.ts'

describe('format', () => {
  it('shortens a figure by its unit', () => {
    expect(shortFigure(46_398_000_000, 'USD')).toBe('$46.4B')
    expect(shortFigure(684_000_000, 'USD')).toBe('$684M')
    expect(shortFigure(684_200, 'USD')).toBe('$684K')
    expect(shortFigure(512, 'USD')).toBe('$512')
    expect(shortFigure(999_600_000, 'USD')).toBe('$1.0B')
    expect(shortFigure(999_600, 'USD')).toBe('$1M')
    expect(shortFigure(-1_200_000_000, 'USD')).toBe('−$1.2B')
    expect(shortFigure(2.1, 'USD per share')).toBe('$2.10')
    expect(shortFigure(-0.5, 'USD per share')).toBe('−$0.50')
    expect(shortFigure(42.86, 'percent')).toBe('42.9%')
    expect(shortFigure(46, 'percent')).toBe('46.0%')
  })

  it('shortens shares, counts, ratios, days and index points', () => {
    expect(shortFigure(1_480_000_000, 'shares')).toBe('1.5B')
    expect(shortFigure(1_024, 'count')).toBe('1K')
    expect(shortFigure(88, 'count')).toBe('88')
    expect(shortFigure(2.345, 'ratio')).toBe('2.35')
    expect(shortFigure(41.6, 'days')).toBe('42')
    expect(shortFigure(132.44, 'index')).toBe('132.4')
    expect(shortFigure(-3.21, 'percent')).toBe('−3.2%')
    expect(shortFigure(-0.001, 'ratio')).toBe('0.00')
  })

  it('words an axis tick without a currency sign on scaled amounts', () => {
    expect(axisTick(0, 'USD')).toBe('0')
    expect(axisTick(20_000_000_000, 'USD')).toBe('20B')
    expect(axisTick(1_500_000_000, 'shares')).toBe('1.5B')
    expect(axisTick(-500_000_000, 'USD')).toBe('−500M')
    expect(axisTick(42.6, 'percent')).toBe('43%')
    expect(axisTick(1.5, 'USD per share')).toBe('$1.50')
    expect(axisTick(2.5, 'ratio')).toBe('2.5')
  })

  it('words the change of a headline', () => {
    const headline = { unit: 'USD', value: 46_398_000_000, previous: 46_309_000_000, change_pct: 0.19 }
    expect(changeWords(headline)).toBe('Up 0.2%')
    expect(changeWords({ ...headline, unit: 'percent', value: 22.1, previous: 24.4, change_pct: null })).toBe(
      'Down from 24.4%',
    )
    expect(changeWords({ ...headline, unit: 'percent', value: 24.42, previous: 24.38, change_pct: null })).toBe(
      'No change',
    )
    expect(changeWords({ ...headline, previous: -1_200_000_000, change_pct: null })).toBe('From −$1.2B')
    expect(changeWords({ ...headline, previous: null, change_pct: null })).toBe('')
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
