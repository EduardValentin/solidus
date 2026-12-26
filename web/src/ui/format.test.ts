import { describe, expect, it, vi } from 'vitest'

import {
  age,
  axisTick,
  calendarDay,
  changeWords,
  changeTone,
  dollars,
  tokens,
  formatFigure,
  growthWords,
  markScale,
  rowUnitWords,
  unitWords,
  runTime,
  shortFigure,
  signedPercent,
  withMinusSign,
} from './format.ts'

describe('format', () => {
  it('groups the thousands of money and of a token count', () => {
    expect(dollars(1234.5)).toBe('$1,234.50')
    expect(tokens(1234567)).toBe('1,234,567')
  })

  it('reads the direction of a change as it shows at one decimal', () => {
    expect([changeTone(0.2), changeTone(-3), changeTone(0.02), changeTone(-0.02)]).toEqual([
      'gain',
      'loss',
      'neutral',
      'neutral',
    ])
  })

  it('writes estimated money to the cent, and a smaller amount as under a cent', () => {
    expect(dollars(3)).toBe('$3.00')
    expect(dollars(0)).toBe('$0.00')
    expect(dollars(0.004)).toBe('under $0.01')
  })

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
    expect(axisTick(1_250_000_000, 'USD')).toBe('1.25B')
  })

  it('writes the labels of one axis on one scale, named once', () => {
    const revenue = markScale([46_398_000_000, 840_000_000, null], 'USD')
    expect(revenue.unit).toBe('$B')
    expect(revenue.label(46_398_000_000)).toBe('46.4')
    expect(revenue.label(840_000_000)).toBe('0.8')
    expect(revenue.label(-1_200_000_000)).toBe('−1.2')
    expect(revenue.label(4_000_000)).toBe('0.004')
    expect(revenue.label(0)).toBe('0.0')

    const written = (value: number, unit: string) => {
      const scale = markScale([value], unit)
      return [scale.label(value), scale.unit]
    }
    expect(written(684_000_000, 'USD')).toEqual(['684.0', '$M'])
    expect(written(1_480_000_000, 'shares')).toEqual(['1.5', 'B'])
    expect(written(1_024, 'count')).toEqual(['1,024', ''])
    expect(written(12_400, 'count')).toEqual(['12.4', 'K'])
    expect(written(42.86, 'percent')).toEqual(['42.9%', '%'])
    expect(written(2.1, 'USD per share')).toEqual(['2.10', '$'])
    expect(written(1.234, 'ratio')).toEqual(['1.23', 'ratio'])
  })

  it('formats each unit to its precision', () => {
    expect(formatFigure(46_398_000_000, 'USD')).toBe('46,398')
    expect(formatFigure(-2_500_000, 'USD')).toBe('−3')
    expect(formatFigure(1_481_200_000, 'shares')).toBe('1,481.2')
    expect(formatFigure(2.1, 'USD per share')).toBe('$2.10')
    expect(formatFigure(2.675, 'USD per share')).toBe('$2.68')
    expect(formatFigure(-0.5, 'USD per share')).toBe('−$0.50')
    expect(formatFigure(42.86, 'percent')).toBe('42.9%')
    expect(formatFigure(2.35, 'ratio')).toBe('2.4')
    expect(formatFigure(41.6, 'days')).toBe('42')
    expect(formatFigure(12_400, 'count')).toBe('12,400')
    expect(formatFigure(-0.04, 'percent')).toBe('0.0%')
    expect(formatFigure(-200_000, 'USD')).toBe('0')
  })

  it('shows an empty value as a dash', () => {
    expect(formatFigure(null, 'USD')).toBe('—')
    expect(formatFigure(null, 'percent')).toBe('—')
  })

  it('words the unit a figure is shown in', () => {
    expect(rowUnitWords('USD')).toBe('US dollars, millions')
    expect(rowUnitWords('shares')).toBe('millions')
    expect(rowUnitWords('USD per share')).toBe('US dollars per share')
    expect(rowUnitWords('percent')).toBe('percent')
  })

  it('signs a percentage', () => {
    expect(signedPercent(4.9)).toBe('+4.9%')
    expect(signedPercent(-6.61)).toBe('−6.6%')
    expect(signedPercent(0.01)).toBe('0.0%')
  })

  it('words the change of a headline and names what it is compared with', () => {
    const headline = { unit: 'USD', value: 46_398e6, previous: 46_309e6, change_pct: 0.19, previous_period: 'FY2025' }
    const amounts = { ...headline, change_pct: null }
    const margin = { ...amounts, unit: 'percent', value: 22.1, previous: 24.4 }

    expect(changeWords(headline)).toBe('Up 0.2% vs FY2025')
    expect(changeWords({ ...headline, previous_period: 'Year ended 31 May 2025' })).toBe(
      'Up 0.2% vs year ended 31 May 2025',
    )
    expect(changeWords(margin)).toBe('Down from 24.4% vs FY2025')
    expect(changeWords({ ...margin, value: 24.42, previous: 24.38 })).toBe('No change vs FY2025')
    expect(changeWords({ ...amounts, previous: -1.2e9 })).toBe('Up from −$1.2B vs FY2025')
    expect(changeWords({ ...amounts, value: -64e6, previous: 15e6, previous_period: 'FY2026 Q1' })).toBe(
      'Down from $15M vs FY2026 Q1',
    )
    expect(changeWords({ ...amounts, previous: null, previous_period: null })).toBe('')
  })

  it('writes a period end as the same day in every time zone', () => {
    expect(calendarDay('2026-05-31')).toBe('31 May 2026')
  })

  it('words a rise, a fall and no change', () => {
    expect(growthWords(0.2)).toBe('Up 0.2%')
    expect(growthWords(-3.4)).toBe('Down 3.4%')
    expect(growthWords(0.04)).toBe('No change')
    expect(growthWords(-0.04)).toBe('No change')
  })

  it('writes the minus sign of a table cell, and leaves a range of dates alone', () => {
    expect(withMinusSign('-64')).toBe('−64')
    expect(withMinusSign('-3.2%')).toBe('−3.2%')
    expect(withMinusSign('31 May 2026')).toBe('31 May 2026')
    expect(withMinusSign('—')).toBe('—')
  })

  it('words the age of a moment', () => {
    vi.useFakeTimers({ now: new Date('2026-12-25T12:00:00Z') })

    expect(age('2026-12-25T11:59:30+00:00')).toBe('just now')
    expect(age('2026-12-25T11:55:00+00:00')).toBe('5m ago')
    expect(age('2026-12-25T09:00:00+00:00')).toBe('3h ago')
    expect(age('2026-12-23T11:00:00+00:00')).toBe('2d ago')
  })
})

describe('runTime', () => {
  it('writes the day and the time of a run', () => {
    expect(runTime('2026-12-25T12:00:00+00:00')).toMatch(/25 Dec 2026, \d\d:00/)
  })
})

describe('unitWords', () => {
  it('names share counts by their scale alone, the series saying they are shares', () => {
    expect(unitWords('shares')).toBe('millions')
  })
})
