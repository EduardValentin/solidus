import { expect, test, type Page, type Route } from '@playwright/test'

import type { components } from '../src/api/schema'
import { NO_QUESTIONS, NO_RESEARCH, NO_UPDATE } from './support.ts'

type Schemas = components['schemas']
type Panel = Schemas['PanelAnswer']
type Data = Schemas['PanelDataAnswer']

const ROIC = { source: 'metric', name: 'roic_pct' }
const ROIC_URL = '/api/companies/NKE/figures/explain?source=metric&name=roic_pct&period_type=FY'
const YEARS = [2017, 2018, 2019, 2020, 2021, 2022, 2023, 2024, 2025, 2026]

const COMPANY = {
  ticker: 'NKE',
  name: 'NIKE, Inc.',
  favourite: false,
  depth: 'loaded',
  loaded_at: '2026-12-25T12:00:00Z',
  refreshed_at: null,
  warning: null,
  jobs: [],
  attention: [],
  revenue: null,
  gaps: { groups: [] },
  waiting: [],
  year_end_changes: [],
}

const panel = (id: number, type: Panel['type'], title: string, level: Panel['level']): Panel => ({
  id,
  key: `panel_${id}`,
  type,
  title,
  level,
  tab: 'overview',
  basis: 'switches',
  sizes: { glance: { w: 3 }, trend: { w: 6 }, all_data: { w: 12 } },
  series: [],
  stacked: false,
  table: null,
  argument: null,
  origin: 'template',
  hidden: false,
  broken: null,
})

const PANELS = [panel(1, 'figure', 'Return on invested capital', 'glance'), panel(2, 'table', 'Returns', 'all_data')]

const data = ({ id, type, title }: Panel): Data => ({
  panel_id: id,
  company: 'NKE',
  type,
  title,
  period_type: 'FY',
  follows_period_switch: true,
  periods: YEARS.map((year) => ({
    fiscal_year: year,
    fiscal_quarter: null,
    period_end: `${year}-05-31`,
    label: `FY${year}`,
    after_transition: null,
  })),
  more_periods: 0,
  series: [
    {
      key: 'roic_pct',
      label: 'Return on invested capital',
      unit: 'percent',
      axis: null,
      role: null,
      figure: ROIC,
      missing: null,
      points: YEARS.map(() => ({ value: 15.3, status: 'computed', text: '15.3%' })),
    },
  ],
  headline: {
    label: 'Return on invested capital',
    unit: 'percent',
    period: 'FY2026',
    value: 15.3,
    last_known: null,
    previous_period: 'FY2025',
    previous: 16.1,
    change_pct: null,
    history: [20.1, 18.4, 16.1, 15.3],
  },
  members: null,
  table: null,
  gap: null,
  unavailable: null,
})

const EXPLANATION: Schemas['ExplainedFigure'] = {
  address: { company: 'NKE', ...ROIC, period_type: 'FY' },
  label: 'Return on invested capital',
  unit: 'percent',
  entry: {
    what: 'The profit after tax earned on the money lenders and owners have put in.',
    why_it_matters: 'It shows whether growth is worth paying for.',
    watch_out: null,
  },
  formula: {
    text: 'nopat / average invested capital',
    fiscal_year: 2026,
    fiscal_quarter: null,
    inputs: [
      {
        name: 'nopat',
        label: 'Operating profit after tax',
        unit: 'USD',
        value: 3_100_000_000,
        status: 'computed',
        counted_as_zero: false,
        text: '3,100',
      },
    ],
    result: 15.3,
    result_text: '15.3%',
  },
  history: null,
  peers: [{ company: 'DECK', name: 'Deckers Outdoor', value: 39.5, fiscal_year: 2026, text: '39.5%', missing: null }],
}

async function openNike(page: Page) {
  const asked: string[] = []
  const unmocked: string[] = []
  const mocks: Record<string, unknown> = {
    '/api/companies': [COMPANY],
    '/api/companies/NKE': COMPANY,
    '/api/companies/NKE/research': NO_RESEARCH,
    '/api/companies/NKE/thread': NO_QUESTIONS,
    '/api/companies/NKE/quarter-update': NO_UPDATE,
    '/api/companies/NKE/layout': {
      company: 'NKE',
      template: { id: 1, name: 'Standard', is_default: true },
      grid: { columns: 12 },
      latest_periods: { FY: { label: 'FY2026', period_end: '2026-05-31' }, Q: null },
      tabs: [{ key: 'overview', label: 'Overview' }],
      panels: PANELS,
      hidden: [],
      defaults: [],
      more: 0,
    },
    '/api/companies/NKE/panels/1/data': data(PANELS[0]),
    '/api/companies/NKE/panels/2/data': data(PANELS[1]),
    '/api/companies/NKE/figures/explain': EXPLANATION,
    '/api/tables/price_history': { rows: [] },
    '/api/tables/peer_links': { rows: [] },
    '/api/runs': { runs: [], more: 0 },
  }
  await page.route('**/api/**', (route: Route) => {
    const url = new URL(route.request().url())
    asked.push(url.pathname + url.search)
    if (url.pathname in mocks) return route.fulfill({ json: mocks[url.pathname] })
    unmocked.push(url.pathname)
    return route.abort()
  })
  await page.goto('/companies/NKE')
  return { unmocked, explained: () => asked.filter((path) => path.includes('/explain')) }
}

test('open the explanation of return on invested capital on NKE by keyboard, read the formula, close with Escape, focus is back on the control', async ({
  page,
}) => {
  const { explained, unmocked } = await openNike(page)
  const tile = page.getByRole('region', { name: 'Return on invested capital', exact: true })
  const control = tile.getByRole('button', { name: /Return on invested capital/ })
  const dialog = page.getByRole('dialog', { name: 'Return on invested capital' })

  await control.hover()
  await expect(dialog).toBeHidden()
  expect(explained()).toEqual([])

  await page.getByRole('radio', { name: 'Annual' }).focus()
  await page.keyboard.press('Tab')
  for (let presses = 0; presses < 10; presses++) {
    if (await control.evaluate((element) => element === document.activeElement)) break
    await page.keyboard.press('Tab')
  }
  await expect(control).toBeFocused()
  await page.keyboard.press('Enter')

  await dialog.getByRole('button', { name: 'Explain' }).press('Enter')
  await expect(dialog.getByRole('heading', { name: 'How it was worked out for NKE, FY2026' })).toBeVisible()
  await expect(dialog.getByText('nopat', { exact: true })).toBeVisible()
  await expect(dialog.getByText('average invested capital', { exact: true })).toBeVisible()
  await expect(dialog.getByRole('row', { name: 'Operating profit after tax 3,100 USD millions' })).toBeVisible()
  await expect(dialog.getByText('Result, FY2026: 15.3%')).toBeVisible()
  expect(explained()).toEqual([ROIC_URL])

  await page.keyboard.press('Escape')
  await expect(page.getByRole('dialog')).toHaveCount(0)
  await expect(control).toBeFocused()

  await page.keyboard.press('Space')
  await expect(dialog).toBeVisible()
  expect(unmocked, 'api calls without a mock').toEqual([])
})

test("a row's explanation opens by keyboard and stays inside a phone's screen", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await openNike(page)

  const scroller = page.getByRole('region', { name: 'Returns, exact values' })
  const control = scroller.getByRole('button', { name: 'Explain Return on invested capital' })
  await control.focus()
  await page.keyboard.press('Space')

  const heading = page.getByRole('dialog').getByRole('heading', { name: 'How it was worked out for NKE, FY2026' })
  await expect(heading).toBeVisible()

  const table = page.locator('div[aria-label="Returns, exact values"]')
  await table.evaluate((element) => element.scrollTo({ left: element.scrollWidth }))
  const [inside, around] = [(await heading.boundingBox())!, (await page.getByRole('dialog').boundingBox())!]
  expect(await table.evaluate((element) => element.scrollLeft)).toBeGreaterThan(0)
  expect(inside.x).toBeGreaterThanOrEqual(around.x)
  expect(inside.x + inside.width).toBeLessThanOrEqual(around.x + around.width)

  await page.keyboard.press('Escape')
  await expect(heading).toBeHidden()
  await expect(control).toBeFocused()
})
