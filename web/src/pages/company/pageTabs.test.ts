import { describe, expect, it } from 'vitest'

import { panel } from '../../panels/testing.ts'
import { tabNamed, tabsOf } from './pageTabs.ts'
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
