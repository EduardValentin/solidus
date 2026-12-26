import { describe, expect, it } from 'vitest'

import type { Panel } from '../../api/panels.ts'
import { isChart } from '../../panels/registry.ts'
import { panel } from '../../panels/testing.ts'
import { phoneOrder, tabNamed, tabsOf } from './pageTabs.ts'
import { TABS } from './testing.tsx'

const PANELS = [
  panel({ id: 1, tab: 'cash-debt' }),
  panel({ id: 2, tab: 'sales-mix' }),
  panel({ id: 3, tab: 'cash-debt' }),
]
const tabs = tabsOf({ tabs: TABS, panels: PANELS })

describe('tabsOf', () => {
  it('leaves out a tab with nothing on it, and keeps Overview and Peers for what stands on them', () => {
    expect(tabs.map((tab) => tab.key)).toEqual(['overview', 'cash-debt', 'sales-mix', 'peers'])
  })

  it('keeps the order of the layout within a tab', () => {
    expect(tabs[1].panels.map((each) => each.id)).toEqual([1, 3])
  })
})

describe('tabNamed', () => {
  it.each([
    ['#sales-mix', 'sales-mix'],
    ['#peers', 'peers'],
    ['#panel-2', 'sales-mix'],
    ['', 'cash-debt'],
    ['#unknown', 'cash-debt'],
    ['#overview', 'overview'],
    ['#panel-99', 'cash-debt'],
  ])('reads %s as %s', (hash, key) => {
    expect(tabNamed(tabs, hash)?.key).toBe(key)
  })
})

describe('phoneOrder', () => {
  const tile = panel({ id: 1, type: 'figure' })
  const chart = panel({ id: 2, type: 'bar_line' })
  const other = panel({ id: 3, type: 'line' })
  const quarter = panel({ id: 4, type: 'built_table', table: 'quarter_results' })
  const usual = [tile, chart, other, quarter]
  const defaults = [9, 1, 2, 3, 4].map((id) => ({ id, level: 'trend', tab: 'overview' }) as const)
  const ids = (panels: Panel[]) => phoneOrder(panels, defaults, isChart).map((each) => each.id)

  it('puts the latest quarter before the first chart', () => {
    expect(ids(usual)).toEqual([1, 4, 2, 3])
  })

  it('keeps the order the owner gave', () => {
    expect(ids([chart, tile, other, quarter])).toEqual([2, 1, 3, 4])
  })

  it('changes nothing without the quarter or without a chart', () => {
    expect(ids([tile, chart])).toEqual([1, 2])
    expect(ids([tile, quarter])).toEqual([1, 4])
  })
})
