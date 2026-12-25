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
  tabs: [{ key: 'overview', label: 'Overview' }],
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
