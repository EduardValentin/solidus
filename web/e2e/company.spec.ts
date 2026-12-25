import { expect, test, type Locator, type Page, type Route } from '@playwright/test'

import type { components } from '../src/api/schema'
import { NO_PROJECTIONS } from './support.ts'

type Schemas = components['schemas']
type Level = Schemas['PanelAnswer']['level']

const NIKE: Schemas['CompanyEntry'] = {
  ticker: 'NKE',
  name: 'NIKE, Inc.',
  favourite: false,
  depth: 'loaded',
  loaded_at: '2026-12-25T12:00:00Z',
  refreshed_at: null,
  warning: null,
  jobs: [],
  attention: [],
  revenue: { years: [{ fiscal_year: 2026, value: 46_400_000_000 }], growth_pct: 0.2, compared_with: 2025, last_known: null },
}

const sizes = { glance: { w: 3, h: 10 }, trend: { w: 6, h: 30 }, all_data: { w: 12, h: 50 } }

const panel = (level: Level, id = 1, title = 'Revenue'): Schemas['PanelAnswer'] => ({
  id,
  key: title.toLowerCase().replaceAll(' ', '_'),
  type: 'line',
  title,
  level,
  tab: 'overview',
  basis: 'switches',
  sizes,
  series: [],
  stacked: false,
  table: null,
  argument: null,
  origin: 'template',
  hidden: false,
  broken: null,
})

const MORE_PANELS = [2, 3, 4, 5, 6].map((id) => panel('trend', id, `Panel ${id}`))

const layout = (level: Level, more: Schemas['PanelAnswer'][]): Schemas['LayoutAnswer'] => ({
  company: 'NKE',
  template: { id: 1, name: 'Standard', is_default: true },
  grid: { columns: 12 },
  latest_periods: { FY: { label: 'FY2026', period_end: '2026-05-31' }, Q: null },
  tabs: [{ key: 'overview', label: 'Overview' }],
  panels: [panel(level), ...more],
  hidden: [],
  defaults: [],
  more: 0,
})

const data = (periodType: string): Schemas['PanelDataAnswer'] => ({
  panel_id: 1,
  company: 'NKE',
  type: 'line',
  title: 'Revenue',
  period_type: periodType,
  follows_period_switch: true,
  periods: [{ fiscal_year: 2026, fiscal_quarter: null, period_end: '2026-05-31', label: 'FY2026' }],
  more_periods: 0,
  series: [
    {
      key: 'revenue',
      label: 'Revenue',
      unit: 'USD',
      axis: null,
      role: null,
      figure: null,
      missing: null,
      points: [{ value: 46_400_000_000, status: 'resolved', text: '46,400' }],
    },
  ],
  headline: null,
  members: null,
  table: null,
  gap: null,
  unavailable: null,
})

type Held = { more?: Schemas['PanelAnswer'][]; status?: Promise<void> }

async function answerFromTheMocks(page: Page, origin: string, { more = [], status }: Held = {}) {
  const elsewhere: string[] = []
  const unmocked: string[] = []
  const asked: string[] = []
  let level: Level = 'trend'
  let linked = false

  const mocks: Record<string, () => unknown> = {
    'GET /api/companies': () => [NIKE],
    'GET /api/projections': () => NO_PROJECTIONS,
    'GET /api/companies/NKE': () => ({ ...NIKE, gaps: { line_items: [], breakdowns: [] }, waiting: [] }),
    'GET /api/runs': () => ({ runs: [], more: 0 }),
    'GET /api/companies/NKE/layout': () => layout(level, more),
    'PUT /api/companies/NKE/layout': () => layout((level = 'all_data'), more),
    'GET /api/companies/NKE/panels/1/data?period_type=FY&limit=200': () => data('FY'),
    'GET /api/companies/NKE/panels/1/data?period_type=Q&limit=200': () => data('Q'),
    ...Object.fromEntries(
      more.map(({ id }) => [`GET /api/companies/NKE/panels/${id}/data`, () => ({ ...data('FY'), panel_id: id })]),
    ),
    'GET /api/tables/peer_links': () => ({ rows: linked ? [{ ticker: 'NKE', peer: 'DECK' }] : [] }),
    'GET /api/companies/search': () => [{ ticker: 'DECK', name: 'Deckers', loaded: true }],
    'PUT /api/companies/NKE/peers/DECK': () => {
      linked = true
      return { ticker: 'NKE', peer: 'DECK', linked, job: null }
    },
  }

  await page.route('**/*', async (route: Route) => {
    const request = route.request()
    const url = new URL(request.url())
    if (url.origin !== origin) {
      elsewhere.push(url.href)
      return route.abort()
    }
    if (!url.pathname.startsWith('/api/')) return route.continue()
    const withQuery = `${request.method()} ${url.pathname}${url.search}`
    const mock = mocks[withQuery] ?? mocks[`${request.method()} ${url.pathname}`]
    if (!mock) {
      unmocked.push(withQuery)
      return route.abort()
    }
    asked.push(withQuery)
    if (url.pathname === '/api/companies/NKE') await status
    return route.fulfill({ json: mock() })
  })

  return { elsewhere, unmocked, asked }
}

async function tabTo(page: Page, target: Locator) {
  await expect(target).toBeVisible()
  for (let presses = 0; presses < 30; presses++) {
    await page.keyboard.press('Tab')
    if (await target.evaluate((element) => element === document.activeElement)) return
  }
  throw new Error(`Tab never reached ${target}`)
}

test("open NKE from the home list, change a panel's level, switch to quarterly, add a peer", async ({
  page,
  baseURL,
}) => {
  const { elsewhere, unmocked, asked } = await answerFromTheMocks(page, new URL(baseURL!).origin)

  await page.goto('/')
  await expect(page.getByRole('heading', { level: 1, name: 'Companies' })).toBeFocused()

  await tabTo(page, page.getByRole('link', { name: /NKE\s*NIKE, Inc\./ }))
  await page.keyboard.press('Enter')
  await expect(page.getByRole('heading', { level: 1, name: 'NIKE, Inc.' })).toBeFocused()
  await expect(page.getByRole('navigation', { name: 'Main' }).getByRole('link', { name: 'NKE' })).toBeVisible()

  const slider = page.getByRole('slider', { name: 'Revenue detail' })
  await expect(page.getByRole('radio', { name: 'Annual' })).toBeChecked()
  await tabTo(page, page.getByRole('radio', { name: 'Annual' }))
  await page.keyboard.press('ArrowRight')
  await expect(page.getByRole('radio', { name: 'Quarterly' })).toBeChecked()
  await expect(page).toHaveURL(/\/companies\/NKE\?period=quarterly$/)
  await expect.poll(() => asked).toContain('GET /api/companies/NKE/panels/1/data?period_type=Q&limit=200')

  await tabTo(page, slider)
  await page.keyboard.press('ArrowRight')
  await expect(slider).toHaveAttribute('aria-valuetext', 'All data')
  await expect.poll(() => asked).toContain('PUT /api/companies/NKE/layout')
  await expect(slider).toBeFocused()

  await tabTo(page, page.getByRole('searchbox', { name: 'Find a peer' }))
  await page.keyboard.type('deck')
  await tabTo(page, page.getByRole('button', { name: 'Add peer Deckers' }))
  await page.keyboard.press('Enter')
  await expect(page.getByRole('button', { name: 'Remove DECK' })).toBeVisible()
  await expect(page.getByRole('searchbox', { name: 'Find a peer' })).toBeFocused()

  expect(elsewhere, 'requests to another origin').toEqual([])
  expect(unmocked, 'api calls without a mock').toEqual([])
})

test('stays at the panel the address names while the page fills, until the owner scrolls', async ({ page, baseURL }) => {
  let answerStatus = () => {}
  const status = new Promise<void>((resolve) => (answerStatus = resolve))
  await answerFromTheMocks(page, new URL(baseURL!).origin, { more: MORE_PANELS, status })

  await page.goto('/companies/NKE#panel-6')
  const named = page.locator('#panel-6')
  await expect(named).toBeInViewport()
  await expect(page.getByRole('heading', { level: 1, name: 'NKE' })).not.toBeInViewport()

  answerStatus()

  const heading = page.getByRole('heading', { level: 1, name: 'NIKE, Inc.' })
  await expect(heading).toBeAttached()
  await expect(page.getByText('FY2026', { exact: true })).not.toHaveCount(0)
  await page.evaluate(() => new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve))))
  await expect(named).toBeInViewport()
  await expect(heading).not.toBeInViewport()

  await page.mouse.wheel(0, -5000)
  await expect(heading).toBeInViewport()
  await page.setViewportSize({ width: 390, height: 844 })
  await page.evaluate(() => new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve))))
  await expect(named).not.toBeInViewport()
})

test("a panel's size follows its level, and a phone shows one column", async ({ page, baseURL }) => {
  await answerFromTheMocks(page, new URL(baseURL!).origin, { more: MORE_PANELS.slice(0, 1) })
  const box = async (name: string) => (await page.getByRole('region', { name, exact: true }).boundingBox())!

  await page.setViewportSize({ width: 1440, height: 900 })
  await page.goto('/companies/NKE')
  await expect(page.getByRole('region', { name: 'Panel 2' })).toBeVisible()
  const [trend, beside] = [await box('Revenue'), await box('Panel 2')]
  expect(beside.y).toBe(trend.y)
  expect(beside.x).toBeGreaterThan(trend.x)

  await page.setViewportSize({ width: 390, height: 844 })
  const [first, second] = [await box('Revenue'), await box('Panel 2')]
  expect(second.x).toBe(first.x)
  expect(second.width).toBe(first.width)
  expect(second.y).toBeGreaterThanOrEqual(first.y + first.height)

  await page.setViewportSize({ width: 1440, height: 900 })
  await page.getByRole('slider', { name: 'Revenue detail' }).press('ArrowRight')
  await expect.poll(async () => (await box('Revenue')).width).toBeGreaterThan(trend.width * 1.9)
  expect((await box('Revenue')).height).toBeGreaterThan(trend.height)
})
