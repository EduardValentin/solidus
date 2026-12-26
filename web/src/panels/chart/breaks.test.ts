import { describe, expect, it } from 'vitest'

import { missingWords, slotsOf, withBreaks } from './breaks.ts'
import type { Drawn } from './drawn.ts'

const year = (fiscal_year: number, fiscal_quarter: number | null = null) => ({
  fiscal_year,
  fiscal_quarter,
  period_end: null,
  label: fiscal_quarter === null ? `FY${fiscal_year}` : `FY${fiscal_year} Q${fiscal_quarter}`,
  after_transition: null,
})

describe('slotsOf', () => {
  it('leaves an empty slot where years or quarters are missing', () => {
    expect(slotsOf([year(2015), year(2022), year(2023)])).toEqual([0, null, 1, 2])
    expect(slotsOf([year(2025, 4), year(2026, 1), year(2026, 3)])).toEqual([0, 1, null, 2])
  })
})

describe('a year end that moved', () => {
  const moved = [year(2019), { ...year(2020), after_transition: '29 Jun 2019 to 3 Jan 2020' }, year(2021)]

  it('breaks the chart at the transition period, also between two years whose names follow on', () => {
    expect(slotsOf(moved)).toEqual([0, null, 1, 2])
  })

  it('names the transition period and no missing year', () => {
    expect(missingWords(moved)).toBe('the transition period 29 Jun 2019 to 3 Jan 2020')
    expect(missingWords([year(2021), { ...year(2023), after_transition: '1 Jan 2022 to 31 Mar 2022' }])).toBe(
      'the transition period 1 Jan 2022 to 31 Mar 2022',
    )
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
