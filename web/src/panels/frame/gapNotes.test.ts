import { describe, expect, it } from 'vitest'

import { panelData, table, years } from '../testing.ts'
import { gapWords } from './gapNotes.ts'

const note = (text: string, ...fiscal_years: number[]) => ({ text, fiscal_years })
const old = note('Revenue: differs in FY2016.', 2016)
const current = note('Debt: no source in FY2025.', 2025)
const decade = panelData({ periods: years(11), gap_notes: [old, current] })
const words = (level: 'glance' | 'trend' | 'all_data', changes = {}, type = 'line', range: 'all' | { last: number } = { last: 5 }) =>
  gapWords({ ...decade, ...changes }, type, level, range)

describe('gapWords', () => {
  it('keeps the notes of the years the level draws', () => {
    expect(words('glance')).toBe(current.text)
    expect(words('trend')).toBe(current.text)
    expect(words('all_data')).toBe(`${old.text} ${current.text}`)
  })

  it('follows the range of a chart, and only of a chart', () => {
    expect(words('trend', {}, 'line', 'all')).toBe(`${old.text} ${current.text}`)
    expect(words('trend', {}, 'table', 'all')).toBe(current.text)
  })

  it('reads the years of a built table from its columns', () => {
    const columns = ['', ...years(11).map((period) => period.label)]
    const built = { periods: [], table: table(columns, []) }

    expect(words('trend', built, 'built_table')).toBe(current.text)
    expect(words('all_data', built, 'built_table')).toBe(`${old.text} ${current.text}`)
  })

  it('keeps every note of a panel that draws no year', () => {
    expect(words('trend', { periods: [] })).toBe(`${old.text} ${current.text}`)
  })

  it('says nothing when no note concerns what is drawn', () => {
    expect(words('glance', { gap_notes: [old] })).toBeNull()
  })
})
