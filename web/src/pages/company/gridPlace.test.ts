import { describe, it, expect } from 'vitest'

import { panel } from '../../panels/testing.ts'
import { panelRows } from './gridPlace.ts'

const stat = panel({ level: 'glance' })
const chart = panel({ id: 1 })
const quarter = panel({ id: 2, type: 'built_table', table: 'quarter_results' })
const table = panel({ id: 3, type: 'table' })

describe('panelRows', () => {
  it('gives the overview chart and latest quarter full rows around the supporting figures', () => {
    expect(panelRows([chart, stat, stat, stat, stat, quarter], new Set())).toEqual([
      { kind: 'single', panels: [chart] },
      { kind: 'stats', panels: [stat, stat, stat, stat] },
      { kind: 'single', panels: [quarter] },
    ])
  })
  it('keeps the main chart full width when arranged next to another chart', () => {
    const main = { ...chart, key: 'revenue_and_margins' }
    expect(panelRows([chart, main, chart], new Set()).map((row) => row.kind)).toEqual(['single', 'single', 'single'])
  })
  it('respects custom order, pairs adjacent charts and gives tables a full row', () => {
    expect(panelRows([quarter, chart, chart, table, stat], new Set()).map((row) => row.kind)).toEqual([
      'single',
      'pair',
      'single',
      'stats',
    ])
  })
  it('expands a matched table or an all data panel across the full width', () => {
    expect(
      panelRows([stat, chart, { ...chart, id: 4, level: 'all_data' }], new Set([stat.id])).map((row) => row.kind),
    ).toEqual(['single', 'single', 'single'])
  })
})
