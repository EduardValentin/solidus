import { describe, expect, it } from 'vitest'

import { panelData, quarters, table, years } from '../testing.ts'
import { gapWords } from './gapNotes.ts'

const note = (text: string, ...fiscal_years: number[]) => ({ text, fiscal_years, kind: 'line_item' as const })
const line = 'Revenue: differs in FY2016; Debt: no source in FY2025.'
const old = note('Revenue: differs in FY2016.', 2016)
const current = note('Debt: no source in FY2025.', 2025)
const decade = panelData({ periods: years(11), gap_notes: [old, current] })
const words = (level: 'glance' | 'trend' | 'all_data', changes = {}, type = 'line', range: 'all' | { last: number } = { last: 5 }) =>
  gapWords({ ...decade, ...changes }, type, level, range)

describe('gapWords', () => {
  it('keeps the notes of the years the level draws', () => {
    expect(words('glance')).toBe(current.text)
    expect(words('trend')).toBe(current.text)
    expect(words('all_data')).toBe(line)
  })

  it('follows the range of a chart, and only of a chart', () => {
    expect(words('trend', {}, 'line', 'all')).toBe(line)
    expect(words('trend', {}, 'table', 'all')).toBe(current.text)
  })

  it('reads the years of a built table from its columns', () => {
    const columns = ['', ...years(11).map((period) => period.label)]
    const built = { periods: [], table: table(columns, []) }

    expect(words('trend', built, 'built_table')).toBe(current.text)
    expect(words('all_data', built, 'built_table')).toBe(line)
  })

  it('keeps every note of a panel that draws no year', () => {
    expect(words('trend', { periods: [] })).toBe(line)
  })

  it('counts the periods of a panel fixed to quarters on an annual page', () => {
    const fixed = { periods: quarters(12), follows_period_switch: false, period_type: 'FY' }
    const first = note('Revenue: no source in FY2024.', quarters(12)[0].fiscal_year)

    expect(words('trend', { ...fixed, gap_notes: [first] }, 'line', { last: 3 })).toBe(first.text)
  })

  it('names three line items and counts the rest, and keeps every year end that moved', () => {
    const items = ['Revenue', 'Debt', 'Cash', 'Inventory', 'Goodwill'].map((label) => note(`${label}: gap.`, 2025))
    const moved = { ...note('No growth is given from FY2024 to FY2025.', 2024, 2025), kind: 'year_end' as const }

    expect(words('trend', { gap_notes: [...items.slice(0, 4), moved] })).toBe(
      `Revenue: gap; Debt: gap; Cash: gap; 1 more line item. ${moved.text}`,
    )
    expect(words('trend', { gap_notes: items })).toBe('Revenue: gap; Debt: gap; Cash: gap; 2 more line items.')
  })

  it('says nothing when no note concerns what is drawn', () => {
    expect(words('glance', { gap_notes: [old] })).toBeNull()
  })
})
