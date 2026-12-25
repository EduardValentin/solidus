import { describe, expect, it } from 'vitest'

import { quarters, years } from '../testing.ts'
import { periodsIn, quickRanges, rangeWords } from './chartRange.ts'

describe('periodsIn', () => {
  it('ends a number of years at the latest period', () => {
    expect(periodsIn({ last: 5 }, years(12), 1)).toEqual([7, 11])
    expect(periodsIn({ last: 1 }, years(12), 1)).toEqual([11, 11])
  })

  it('counts four quarters to a year', () => {
    expect(periodsIn({ last: 5 }, quarters(40), 4)).toEqual([20, 39])
  })

  it('takes every period when there are fewer, and at all', () => {
    expect(periodsIn({ last: 5 }, years(3), 1)).toEqual([0, 2])
    expect(periodsIn('all', years(12), 1)).toEqual([0, 11])
  })

  it('includes both ends of an exact range, which may be one period', () => {
    expect(periodsIn({ from: 'FY2020', to: 'FY2022' }, years(12), 1)).toEqual([5, 7])
    expect(periodsIn({ from: 'FY2020', to: 'FY2020' }, years(12), 1)).toEqual([5, 5])
  })

  it('falls back to five years when an end no longer exists', () => {
    expect(periodsIn({ from: 'FY1999', to: 'FY2022' }, years(12), 1)).toEqual([7, 11])
    expect(periodsIn({ from: 'FY2020', to: 'FY2040' }, years(12), 1)).toEqual([7, 11])
  })
})

describe('rangeWords', () => {
  it('names the first and last period, or the only one', () => {
    expect(rangeWords(years(5))).toBe('FY2022 – FY2026')
    expect(rangeWords(years(1))).toBe('FY2026')
    expect(rangeWords([])).toBe('')
  })
})

describe('quickRanges', () => {
  it.each([
    [3, 1, [1, 3]],
    [5, 1, [1, 3, 5]],
    [12, 1, [1, 3, 5, 10]],
    [8, 4, [1]],
    [40, 4, [1, 3, 5, 10]],
  ])('offers of %i periods, %i to a year, the years %j and all', (count, perYear, offered) => {
    expect(quickRanges(count, perYear)).toEqual([...offered.map((last) => ({ last })), 'all'])
  })
})
