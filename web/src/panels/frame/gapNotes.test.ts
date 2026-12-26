import { describe, expect, it } from 'vitest'

import { panelData, quarters, table, years } from '../testing.ts'
import { gapNotes } from './gapNotes.ts'

const note = (text: string, ...fiscal_years: number[]) => ({ text, fiscal_years, kind: 'line_item' as const })
const old = note('Revenue: differs in FY2016.', 2016)
const current = note('Debt: no source in FY2025.', 2025)
const lines = [old.text, current.text]
const decade = panelData({ periods: years(11), gap_notes: [old, current] })
const words = (
  level: 'glance' | 'trend' | 'all_data',
  changes = {},
  type = 'line',
  range: 'all' | { last: number } = { last: 5 },
) => gapNotes({ ...decade, ...changes, type }, level, range)

describe('gapNotes', () => {
  it('keeps the notes of the years the level draws', () => {
    expect(words('glance')).toEqual([current.text])
    expect(words('trend')).toEqual([current.text])
    expect(words('all_data')).toEqual(lines)
  })

  it('follows the range of a chart, and only of a chart', () => {
    expect(words('trend', {}, 'line', 'all')).toEqual(lines)
    expect(words('trend', {}, 'table', 'all')).toEqual([current.text])
  })

  it('reads the years of a built table from its columns', () => {
    const columns = ['', ...years(11).map((period) => period.label)]
    const built = { periods: [], table: table(columns, []) }

    expect(words('trend', built, 'built_table')).toEqual([current.text])
    expect(words('all_data', built, 'built_table')).toEqual(lines)
  })

  it('keeps every note of a panel that draws no year', () => {
    expect(words('trend', { periods: [] })).toEqual(lines)
  })

  it('counts the periods of a panel fixed to quarters on an annual page', () => {
    const fixed = { periods: quarters(12), follows_period_switch: false, period_type: 'FY' }
    const first = note('Revenue: no source in FY2024.', quarters(12)[0].fiscal_year)

    expect(words('trend', { ...fixed, gap_notes: [first] }, 'line', { last: 3 })).toEqual([first.text])
  })

  it('lists all affected line items and year ends in the panel dialog', () => {
    const items = ['Revenue', 'Debt', 'Cash', 'Inventory', 'Goodwill'].map((label) => note(`${label}: gap.`, 2025))
    const moved = { ...note('No growth is given from FY2024 to FY2025.', 2024, 2025), kind: 'year_end' as const }

    const notes = [...items, moved]
    expect(words('trend', { gap_notes: notes })).toEqual(notes.map(({ text }) => text))
  })

  it('says nothing when no note concerns what is drawn', () => {
    expect(words('glance', { gap_notes: [old] })).toEqual([])
  })
})
