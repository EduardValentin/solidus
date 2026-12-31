import type { Layout } from '../../api/panels.ts'
import type { Template } from '../../api/templates.ts'
import { panel } from '../../panels/testing.ts'

/**
 * NKE's page: the template's panels 1 to 4, of which 2 stands first and 4 is hidden, and its own panel 9.
 * Panel 1 is at another level than its default.
 */
export const layout = (): Layout => ({
  company: 'NKE',
  template: { id: 1, name: 'Standard', is_default: true },
  grid: { columns: 12 },
  latest_periods: { FY: { label: 'FY2026', period_end: '2026-05-31' }, Q: null },
  tabs: [
    { key: 'overview', label: 'Overview' },
    { key: 'growth-returns', label: 'Growth & returns' },
    { key: 'cash-debt', label: 'Cash & debt' },
    { key: 'sales-mix', label: 'Sales mix' },
    { key: 'statements', label: 'Statements' },
    { key: 'peers', label: 'Peers' },
    { key: 'insiders', label: 'Insiders' },
  ],
  panels: [
    panel({ id: 2, key: 'cash', type: 'figure', title: 'Free cash flow' }),
    panel({ id: 1, key: 'revenue', type: 'figure', title: 'Revenue', level: 'all_data' }),
    panel({ id: 3, key: 'returns', type: 'figure', title: 'Returns' }),
    panel({ id: 9, key: 'stores', title: 'Stores', origin: 'company' }),
  ],
  hidden: [{ id: 4, key: 'balance', title: null, level: 'glance', tab: 'overview' }],
  defaults: [
    { id: 1, level: 'trend', tab: 'overview' },
    { id: 2, level: 'trend', tab: 'overview' },
    { id: 3, level: 'trend', tab: 'overview' },
    { id: 4, level: 'trend', tab: 'overview' },
    { id: 9, level: 'trend', tab: 'overview' },
  ],
  more: 0,
})

/** NKE's page over two tabs: panel 3 and the hidden panel 4 stand on Cash & debt. */
export function tabbedLayout(): Layout {
  const page = layout()
  const onCash = <T extends { id: number; tab: Layout['defaults'][number]['tab'] }>(panels: T[]) =>
    panels.map((each) => (each.id === 3 || each.id === 4 ? { ...each, tab: 'cash-debt' as const } : each))
  return { ...page, panels: onCash(page.panels), hidden: onCash(page.hidden), defaults: onCash(page.defaults) }
}

/** NKE's template as it is arranged itself. */
export const standard = (): Template => ({
  id: 1,
  name: 'Standard',
  is_default: true,
  companies: ['DECK', 'LULU', 'NKE'],
  grid: { columns: 12 },
  panels: [
    panel({ id: 1, key: 'revenue', type: 'figure', title: 'Revenue' }),
    panel({ id: 2, key: 'cash', type: 'figure', title: 'Free cash flow' }),
    panel({ id: 3, key: 'returns', type: 'figure', title: 'Returns' }),
    panel({ id: 4, key: 'balance', type: 'figure', title: 'Balance' }),
  ],
})

export const retail = (): Template => ({
  id: 2,
  name: 'Retail',
  is_default: false,
  companies: ['ULTA'],
  grid: { columns: 12 },
  panels: [panel({ id: 21, key: 'inventory', title: 'Inventory' })],
})

/** NKE's page once it follows Retail. */
export const retailLayout = (): Layout => ({
  company: 'NKE',
  template: { id: 2, name: 'Retail', is_default: false },
  grid: { columns: 12 },
  latest_periods: layout().latest_periods,
  tabs: layout().tabs,
  panels: [...retail().panels, panel({ id: 9, key: 'stores', title: 'Stores', origin: 'company' })],
  hidden: [],
  defaults: [
    { id: 21, level: 'trend', tab: 'overview' },
    { id: 9, level: 'trend', tab: 'overview' },
  ],
  more: 0,
})

/** NKE's page with nothing of its template changed. */
export const untouchedLayout = (): Layout => ({
  ...layout(),
  panels: [...standard().panels, panel({ id: 9, key: 'stores', title: 'Stores', origin: 'company' })],
  hidden: [],
})
