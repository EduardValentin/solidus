import { describe, expect, it } from 'vitest'

import type { components } from '../../api/schema'
import { panel } from '../../panels/testing.ts'
import { judgmentLookup } from './judgmentLookup.ts'
import { judgment, section } from './testing.ts'

const figure = (source: string, name: string) =>
  ({ key: name, label: null, figure: { source, name }, formula: null, inputs: {} }) as components['schemas']['SeriesDescription']

const built = (id: number, table: string) => panel({ id, type: 'built_table', table })

describe('judgmentLookup', () => {
  it('puts a statement judgment on each built table that shows it', () => {
    const sheet = judgment()
    const debt = judgment('statement:debt_and_footnotes')
    const panels = [built(1, 'balance_sheet'), built(2, 'balance_sheet'), built(3, 'income_statement')]

    expect(judgmentLookup([sheet, debt], panels)).toMatchObject({ frame: { 1: [sheet, debt], 2: [sheet, debt] }, rows: {} })
  })

  it('puts a line judgment on the row of a table panel', () => {
    const revenue = judgment('line:line_item:revenue', { shown_with: null })
    const panels = [panel({ id: 1, type: 'table', series: [figure('line_item', 'revenue')] })]

    expect(judgmentLookup([revenue], panels)).toMatchObject({ frame: {}, rows: { 1: { 'line_item:revenue': revenue } } })
  })

  it('hands every line judgment to a built table, whose rows come with its data', () => {
    const revenue = judgment('line:line_item:revenue', { shown_with: null })

    expect(judgmentLookup([revenue], [built(1, 'balance_sheet')]).rows).toEqual({ 1: { 'line_item:revenue': revenue } })
  })

  it('puts a line judgment on the frame of a chart', () => {
    const member = judgment('line:breakdown:segments/North America', { shown_with: null })
    const panels = [
      panel({ id: 1, type: 'bar', series: [figure('breakdown', 'segments/North America')] }),
      panel({ id: 2, type: 'line', series: [figure('line_item', 'revenue')] }),
    ]

    expect(judgmentLookup([member], panels)).toMatchObject({ frame: { 1: [member] }, rows: {} })
  })

  it('puts a panel judgment on its panel', () => {
    const judged = judgment('panel:2', { shown_with: null })

    expect(judgmentLookup([judged], [panel({ id: 1 }), panel({ id: 2 })])).toMatchObject({ frame: { 2: [judged] }, rows: {} })
  })

  it('treats a KPI like a line', () => {
    const stores = judgment('kpi:stores_opened', { shown_with: null })
    const series = [figure('kpi', 'stores_opened')]
    const panels = [
      panel({ id: 1, type: 'table', series }),
      panel({ id: 2, type: 'figure', series }),
      built(3, 'balance_sheet'),
    ]

    expect(judgmentLookup([stores], panels)).toMatchObject({
      frame: { 2: [stores] },
      rows: { 1: { 'kpi:stores_opened': stores }, 3: { 'kpi:stores_opened': stores } },
    })
  })

  it('leaves out a withheld judgment and counts it as written', () => {
    const withheld = judgment('statement:balance_sheet', { state: 'has_findings' })
    const missing = judgment('panel:1', { state: 'missing', level: null })

    expect(judgmentLookup([withheld, missing, section()], [built(1, 'balance_sheet')])).toMatchObject({
      frame: {},
      rows: {},
      written: new Set(['statement:balance_sheet']),
    })
  })
})
