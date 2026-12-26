import { describe, expect, it } from 'vitest'

import type { PanelLine } from '../../api/panels.ts'
import { findLines } from './findLines.ts'
import { line } from './testing.tsx'

const LINES: PanelLine[] = [
  line({ panel: 'Revenue', label: 'Revenue', kind: 'panel' }),
  line({ panel: 'Revenue', label: 'Revenue', kind: 'series' }),
  line({ panel: 'Balance sheet', label: 'Balance sheet', kind: 'panel', panel_id: 5 }),
  line({ panel: 'Balance sheet', label: 'Total debt', kind: 'row', row: 2, panel_id: 5 }),
  line({ panel: 'Income statement', label: 'Diluted earnings per share', kind: 'row', abbreviations: ['eps'], panel_id: 6 }),
]
const found = (query: string) => findLines(LINES, query).map((each) => `${each.panel}: ${each.label}`)

describe('findLines', () => {
  it('lists the panels before anything is typed', () => {
    expect(found('  ')).toEqual(['Revenue: Revenue', 'Balance sheet: Balance sheet'])
  })

  it('finds part of a name in any case', () => {
    expect(found('Total DE')).toEqual(['Balance sheet: Total debt'])
  })

  it('finds a common abbreviation', () => {
    expect(found('EPS')).toEqual(['Income statement: Diluted earnings per share'])
  })

  it("finds a panel by the abbreviation of the series that bears its title, and names it once", () => {
    const tile = [
      line({ panel: 'Return on invested capital', label: 'Return on invested capital', kind: 'panel', panel_id: 7 }),
      line({ panel: 'Return on invested capital', label: 'Return on invested capital', kind: 'series', panel_id: 7, abbreviations: ['roic'] }),
    ]

    expect(findLines(tile, 'roic').map((each) => [each.panel_id, each.kind])).toEqual([[7, 'panel']])
  })

  it('names a panel once when its only series bears its title', () => {
    expect(found('revenue')).toEqual(['Revenue: Revenue'])
  })
})
