import { describe, expect, it } from 'vitest'

import { missingWords, slotsOf, withBreaks } from './breaks.ts'
import type { Drawn } from './drawn.ts'

const year = (fiscal_year: number, fiscal_quarter: number | null = null) => ({
  fiscal_year,
  fiscal_quarter,
  period_end: null,
  label: fiscal_quarter === null ? `FY${fiscal_year}` : `FY${fiscal_year} Q${fiscal_quarter}`,
})

describe('slotsOf', () => {
  it('leaves an empty slot where years or quarters are missing', () => {
    expect(slotsOf([year(2015), year(2022), year(2023)])).toEqual([0, null, 1, 2])
    expect(slotsOf([year(2025, 4), year(2026, 1), year(2026, 3)])).toEqual([0, 1, null, 2])
  })
})

describe('withBreaks', () => {
  it('has no value in the empty slot, so no line crosses it', () => {
    const drawn = { values: [1, 2] } as unknown as Drawn

    expect(withBreaks([year(2015), year(2022)], [drawn]).drawn[0].values).toEqual([1, null, 2])
  })
})

describe('missingWords', () => {
  it('names the periods the breaks stand for', () => {
    expect(missingWords([year(2015), year(2022)])).toBe('FY2016 – FY2021')
    expect(missingWords([year(2025, 4), year(2026, 2)])).toBe('FY2026 Q1')
    expect(missingWords([year(2025), year(2026)])).toBe('')
  })
})
