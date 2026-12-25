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
  panels: [
    panel({ id: 2, key: 'cash', title: 'Free cash flow' }),
    panel({ id: 1, key: 'revenue', title: 'Revenue', level: 'all_data' }),
    panel({ id: 3, key: 'returns', title: 'Returns' }),
    panel({ id: 9, key: 'stores', title: 'Stores', origin: 'company' }),
  ],
  hidden: [{ id: 4, key: 'balance', title: null, level: 'glance' }],
  defaults: [
    { id: 1, level: 'trend' },
    { id: 2, level: 'trend' },
    { id: 3, level: 'trend' },
    { id: 4, level: 'trend' },
    { id: 9, level: 'trend' },
  ],
  more: 0,
})

/** NKE's template as it is arranged itself. */
export const standard = (): Template => ({
  id: 1,
  name: 'Standard',
  is_default: true,
  companies: ['DECK', 'LULU', 'NKE'],
  grid: { columns: 12 },
  panels: [
    panel({ id: 1, key: 'revenue', title: 'Revenue' }),
    panel({ id: 2, key: 'cash', title: 'Free cash flow' }),
    panel({ id: 3, key: 'returns', title: 'Returns' }),
    panel({ id: 4, key: 'balance', title: 'Balance' }),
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
  panels: [...retail().panels, panel({ id: 9, key: 'stores', title: 'Stores', origin: 'company' })],
  hidden: [],
  defaults: [
    { id: 21, level: 'trend' },
    { id: 9, level: 'trend' },
  ],
  more: 0,
})

/** NKE's page with nothing of its template changed. */
export const untouchedLayout = (): Layout => ({
  ...layout(),
  panels: [...standard().panels, panel({ id: 9, key: 'stores', title: 'Stores', origin: 'company' })],
  hidden: [],
})
