import type { Layout } from '../../api/panels.ts'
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
    panel({ id: 2, key: 'cash', title: 'Free cash flow' }),
    panel({ id: 1, key: 'revenue', title: 'Revenue', level: 'all_data' }),
    panel({ id: 3, key: 'returns', title: 'Returns' }),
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
