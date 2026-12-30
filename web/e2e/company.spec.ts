import { expect, test, type Locator, type Page, type Route } from '@playwright/test'

import type { components } from '../src/api/schema'
import { NO_PROJECTIONS, NO_QUESTIONS, NO_RESEARCH, NO_UPDATE, sidewaysScroll } from './support.ts'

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
  revenue: {
    years: [{ fiscal_year: 2026, value: 46_400_000_000 }],
    growth_pct: 0.2,
    compared_with: 2025,
    last_known: null,
  },
}

const sizes = { glance: { w: 3 }, trend: { w: 6 }, all_data: { w: 12 } }

const panel = (
  level: Level,
  id = 1,
  title = 'Revenue',
  changes: Partial<Schemas['PanelAnswer']> = {},
): Schemas['PanelAnswer'] => ({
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
  ...changes,
})

const TABS: Schemas['TabName'][] = [
  { key: 'overview', label: 'Overview' },
  { key: 'growth-returns', label: 'Growth & returns' },
  { key: 'cash-debt', label: 'Cash & debt' },
  { key: 'sales-mix', label: 'Sales mix' },
  { key: 'statements', label: 'Statements' },
  { key: 'peers', label: 'Peers' },
  { key: 'insiders', label: 'Insiders' },
]

const ON_EVERY_TAB = [
  ...[2, 3, 4].map((id) => panel('glance', id, `Tile ${id}`, { type: 'figure' })),
  ...TABS.slice(1).flatMap(({ key }, place) =>
    [1, 2].map((each) => panel('trend', 10 * (place + 1) + each, `${key} ${each}`, { tab: key })),
  ),
]

const MORE_PANELS = [2, 3, 4, 5, 6].map((id) => panel('trend', id, `Panel ${id}`))

const layout = (level: Level, more: Schemas['PanelAnswer'][]): Schemas['LayoutAnswer'] => ({
  company: 'NKE',
  template: { id: 1, name: 'Standard', is_default: true },
  grid: { columns: 12 },
  latest_periods: { FY: { label: 'FY2026', period_end: '2026-05-31' }, Q: null },
  tabs: TABS,
  panels: [level === 'glance' ? panel(level, 1, 'Revenue', { type: 'figure' }) : panel(level), ...more],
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
  periods: [
    { fiscal_year: 2026, fiscal_quarter: null, period_end: '2026-05-31', label: 'FY2026', after_transition: null },
  ],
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

const HEADLINE: Schemas['PanelDataAnswer']['headline'] = {
  label: 'Revenue',
  unit: 'USD',
  period: 'FY2026',
  value: 46_400_000_000,
  last_known: null,
  previous_period: 'FY2025',
  previous: 46_300_000_000,
  change_pct: 0.2,
  history: [44e9, 49e9, 51e9, 46.3e9, 46.4e9],
}

type Held = {
  more?: Schemas['PanelAnswer'][]
  status?: Promise<void>
  saving?: Promise<void>
  first?: Level
  headline?: boolean
}

async function answerFromTheMocks(
  page: Page,
  origin: string,
  { more = [], status, saving, first = 'trend', headline = false }: Held = {},
) {
  const elsewhere: string[] = []
  const unmocked: string[] = []
  const asked: string[] = []
  let level: Level = first
  const dataOf = (periodType: string) => ({ ...data(periodType), headline: headline ? HEADLINE : null })
  let linked = false

  const mocks: Record<string, () => unknown> = {
    'GET /api/tables/price_history': () => ({ rows: [] }),
    'GET /api/companies': () => [NIKE],
    'GET /api/projections': () => NO_PROJECTIONS,
    'GET /api/companies/NKE': () => ({ ...NIKE, gaps: { groups: [] }, waiting: [], year_end_changes: [] }),
    'GET /api/runs': () => ({ runs: [], more: 0 }),
    'GET /api/companies/NKE/research': () => NO_RESEARCH,
    'GET /api/companies/NKE/quarter-update': () => NO_UPDATE,
    'GET /api/companies/NKE/thread': () => NO_QUESTIONS,
    'GET /api/companies/NKE/layout': () => layout(level, more),
    'PUT /api/companies/NKE/layout': () => layout(level, more),
    'GET /api/companies/NKE/panels/1/data?period_type=FY&limit=200': () => dataOf('FY'),
    'GET /api/companies/NKE/panels/1/data?period_type=Q&limit=200': () => dataOf('Q'),
    ...Object.fromEntries(
      more.map(({ id }) => [`GET /api/companies/NKE/panels/${id}/data`, () => ({ ...dataOf('FY'), panel_id: id })]),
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
    if (withQuery === 'PUT /api/companies/NKE/layout') {
      await saving
      level = request.postDataJSON().panels[0].level
    }
    if (url.pathname === '/api/companies/NKE') await status
    return route.fulfill({ json: mock() })
  })

  return { elsewhere, unmocked, asked }
}

async function tabTo(page: Page, target: Locator, key = 'Tab') {
  await expect(target).toBeVisible()
  for (let presses = 0; presses < 30; presses++) {
    await page.keyboard.press(key)
    if (await target.evaluate((element) => element === document.activeElement)) return
  }
  throw new Error(`${key} never reached ${target}`)
}

test('focus follows a panel into the headline strip and back to its chart', async ({ page, baseURL }) => {
  let saved!: () => void
  const saving = new Promise<void>((resolve) => (saved = resolve))
  await answerFromTheMocks(page, new URL(baseURL!).origin, { headline: true, saving })
  await page.goto('/companies/NKE')
  const actions = page.getByRole('button', { name: 'Revenue actions' })
  await actions.click()
  await page.getByRole('radio', { name: 'Trend' }).press('ArrowLeft')
  await page.keyboard.press('Enter')
  const stat = page.getByRole('button', { name: /^Revenue [$]/ })
  await expect(stat).toBeFocused()
  await page.keyboard.press('Enter')
  const detail = page.getByRole('radio', { name: 'Glance' })
  await expect(detail).toBeChecked()
  const response = page.waitForResponse((response) => response.request().method() === 'PUT')
  saved()
  await response
  await detail.press('ArrowRight')
  await page.keyboard.press('Enter')
  await expect(actions).toBeFocused()
  const chart = page.getByRole('region', { name: 'Revenue', exact: true })
  await chart.getByRole('button', { name: 'Data table' }).press('Enter')
  await expect(chart.getByRole('table', { name: 'Revenue, exact values' })).toBeVisible()
  await chart.getByRole('button', { name: 'Hide table' }).click()
  await expect(chart.getByRole('table')).toHaveCount(0)
})

test('Space takes the detail an arrow key moved to', async ({ page, baseURL }) => {
  const { asked } = await answerFromTheMocks(page, new URL(baseURL!).origin)
  await page.goto('/companies/NKE')

  await page.getByRole('button', { name: 'Revenue actions' }).press('Enter')
  await expect(page.getByRole('radio', { name: 'Trend' })).toBeFocused()
  await page.keyboard.press('ArrowRight')
  await page.keyboard.press('Space')

  await expect(page.getByRole('table', { name: 'Revenue, exact values' })).toBeVisible()
  expect(asked.filter((each) => each === 'PUT /api/companies/NKE/layout')).toHaveLength(1)
})

test('the insiders table shows a figure beside each name on a phone', async ({ page, baseURL }) => {
  const insiders = panel('trend', 2, 'Insider trades', { type: 'built_table', table: 'insider_transactions' })
  await answerFromTheMocks(page, new URL(baseURL!).origin, { more: [insiders] })
  await page.route('**/api/companies/NKE/panels/2/data*', (route) =>
    route.fulfill({
      json: {
        ...data('FY'),
        panel_id: 2,
        type: 'built_table',
        title: 'Insider trades',
        periods: [],
        series: [],
        table: {
          name: 'insider_transactions',
          title: 'Insider trades',
          columns: ['Person', 'Role', 'Shares bought on the open market', 'Average price paid'],
          rows: [
            {
              figure: null,
              cells: ['Alexandra Example-Longname', 'Executive Vice President and Chief Financial Officer']
                .map((text) => ({ text, value: null }))
                .concat([
                  { text: '12,500', value: null },
                  { text: '71.20', value: null },
                ]),
            },
          ],
          notes: [],
          preview_rows: [0],
        },
      },
    }),
  )
  await page.setViewportSize({ width: 393, height: 852 })
  await page.goto('/companies/NKE')

  const row = page.getByRole('row', { name: /Alexandra Example-Longname/ })
  await expect(row.getByRole('rowheader')).toContainText('Chief Financial Officer')
  await row.getByRole('rowheader').scrollIntoViewIfNeeded()
  await expect(row.getByText('12,500')).toBeInViewport({ ratio: 1 })
})

test("open NKE from the home list, change a panel's level, switch to quarterly, add a peer", async ({
  page,
  baseURL,
}) => {
  const { elsewhere, unmocked, asked } = await answerFromTheMocks(page, new URL(baseURL!).origin)

  await page.goto('/')
  await expect(page.getByRole('heading', { level: 1, name: 'Companies' })).toBeFocused()

  await tabTo(page, page.getByRole('link', { name: /NKE\s*NIKE, Inc\./ }))
  await page.keyboard.press('Enter')
  await expect(page.getByRole('heading', { level: 1, name: 'NKE' })).toBeFocused()
  await expect(page.getByRole('navigation', { name: 'Company' }).getByRole('link', { name: 'Overview' })).toBeVisible()

  const actions = page.getByRole('button', { name: 'Revenue actions' })
  await expect(page.getByRole('radio', { name: 'Annual' })).toBeChecked()
  await tabTo(page, page.getByRole('radio', { name: 'Annual' }))
  await page.keyboard.press('ArrowRight')
  await expect(page.getByRole('radio', { name: 'Quarterly' })).toBeChecked()
  await expect(page).toHaveURL(/\/companies\/NKE\?period-1=quarterly$/)
  await expect.poll(() => asked).toContain('GET /api/companies/NKE/panels/1/data?period_type=Q&limit=200')

  await tabTo(page, actions)
  await page.keyboard.press('Enter')
  await expect(page.getByRole('radio', { name: 'Trend' })).toBeFocused()
  await page.keyboard.press('ArrowRight')
  await page.keyboard.press('Enter')
  await expect(page.getByRole('table', { name: 'Revenue, exact values' })).toBeVisible()
  await expect.poll(() => asked).toContain('PUT /api/companies/NKE/layout')
  await expect(actions).toBeFocused()

  await tabTo(page, page.getByRole('link', { name: 'Overview' }), 'Shift+Tab')
  await page.keyboard.press('ArrowRight')
  await page.keyboard.press('Enter')
  await expect(page).toHaveURL(/\/companies\/NKE\?period-1=quarterly#peers$/)
  await tabTo(page, page.getByRole('searchbox', { name: 'Find a peer' }))
  await page.keyboard.type('deck')
  await tabTo(page, page.getByRole('button', { name: 'Add peer Deckers' }))
  await page.keyboard.press('Enter')
  await expect(page.getByRole('button', { name: 'Remove DECK' })).toBeVisible()
  await expect(page.getByRole('searchbox', { name: 'Find a peer' })).toBeFocused()

  expect(elsewhere, 'requests to another origin').toEqual([])
  expect(unmocked, 'api calls without a mock').toEqual([])
})

test('stays at the panel the address names while the page fills, until the owner scrolls', async ({
  page,
  baseURL,
}) => {
  let answerStatus = () => {}
  const status = new Promise<void>((resolve) => (answerStatus = resolve))
  await answerFromTheMocks(page, new URL(baseURL!).origin, { more: MORE_PANELS, status })

  await page.goto('/companies/NKE#panel-6')
  const named = page.locator('#panel-6')
  await expect(named).toBeInViewport()
  await expect(page.getByRole('heading', { level: 1, name: 'NKE' })).not.toBeInViewport()

  answerStatus()

  const heading = page.getByRole('heading', { level: 1, name: 'NKE' })
  await expect(heading).toBeAttached()
  await expect(page.getByRole('slider', { name: /FY2026/ })).not.toHaveCount(0)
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
  await page.getByRole('button', { name: 'Revenue actions' }).click()
  await page.getByText('All data', { exact: true }).click()
  await expect.poll(async () => (await box('Revenue')).width).toBeGreaterThan(trend.width * 1.9)
  expect((await box('Revenue')).height).toBeGreaterThan(trend.height)
})

test('a tab is opened by its address, by back and by reload, and only its panels are asked for', async ({
  page,
  baseURL,
}) => {
  const { asked, unmocked } = await answerFromTheMocks(page, new URL(baseURL!).origin, { more: ON_EVERY_TAB })
  const askedPanels = () => asked.flatMap((url) => /panels\/(\d+)\/data/.exec(url)?.[1] ?? [])
  const selected = page.getByRole('navigation', { name: 'Company' }).locator('a[aria-current="page"]')

  await page.goto('/companies/NKE#cash-debt')
  await expect(selected).toHaveText('Cash & debt')
  await expect(
    page.getByRole('region', { name: 'cash-debt 2' }).getByRole('slider', { name: /FY2026/ }),
  ).toBeVisible()
  expect(new Set(askedPanels())).toEqual(new Set(['21', '22']))

  await page.getByRole('link', { name: 'Sales mix' }).click()
  await expect(page).toHaveURL(/#sales-mix$/)
  await page.goBack()
  await expect(selected).toHaveText('Cash & debt')
  await page.goForward()
  await expect(selected).toHaveText('Sales mix')
  await page.reload()
  await expect(selected).toHaveText('Sales mix')
  await expect(page.getByRole('region', { name: 'cash-debt 1' })).toBeHidden()
  expect(unmocked, 'api calls without a mock').toEqual([])
})

for (const { width, height } of [
  { width: 1440, height: 900 },
  { width: 390, height: 844 },
]) {
  test(`the selected statement stays below the company navigation, ${width} wide`, async ({ page, baseURL }) => {
    await answerFromTheMocks(page, new URL(baseURL!).origin, { more: ON_EVERY_TAB })
    await page.setViewportSize({ width, height })
    await page.goto('/companies/NKE#statements')
    const list = page.getByRole('navigation', { name: 'Company' })
    const target = page.getByRole('region', { name: 'statements 2' })
    await expect(target).toBeHidden()
    const choice = page.getByRole('link', { name: 'statements 2', exact: true })
    if (width < 761) await page.getByRole('button', { name: 'statements 1', exact: true }).click()
    await choice.click()
    if (width >= 761) await expect(choice).toHaveAttribute('aria-current', 'page')
    await expect(target).toBeVisible()
    if (width < 1001) {
      const picker = page.getByRole('button', { name: 'Statements', exact: true })
      await expect(picker).toBeInViewport()
      const box = (await picker.boundingBox())!
      expect((await target.boundingBox())!.y).toBeGreaterThanOrEqual(box.y + box.height)
      await picker.click()
      await expect(list.getByRole('link')).toHaveCount(10)
      await page.keyboard.press('Escape')
      await page.setViewportSize({ width, height: 400 })
      await target.evaluate((element) => element.scrollIntoView())
      await expect(target).toBeInViewport()
    } else {
      await expect(list.getByRole('link')).toHaveCount(10)
      await expect(list).toBeInViewport()
      const bar = (await list.boundingBox())!
      expect((await target.boundingBox())!.y).toBeGreaterThanOrEqual(bar.y + bar.height)
    }
    expect(await sidewaysScroll(page)).toBeLessThanOrEqual(0)
  })

  test(`Overview shows its four headline figures without scrolling, ${width} wide`, async ({ page, baseURL }) => {
    await answerFromTheMocks(page, new URL(baseURL!).origin, { more: ON_EVERY_TAB, headline: true, first: 'glance' })
    await page.setViewportSize({ width, height })
    await page.goto('/companies/NKE')

    for (const name of ['Revenue', 'Tile 2', 'Tile 3', 'Tile 4']) {
      const tile = page.getByRole('region', { name, exact: true })
      await expect(tile.getByText('+0.2%')).toBeInViewport({ ratio: 1 })
    }
  })
}

for (const width of [393, 1440]) {
  test(`loading and resolved Stats occupy the same space at ${width}px`, async ({ page, baseURL }) => {
    await answerFromTheMocks(page, new URL(baseURL!).origin, { more: ON_EVERY_TAB, first: 'glance' })
    let release!: () => void
    const loading = new Promise<void>((resolve) => (release = resolve))
    const names = ['Revenue', 'Tile 2', 'Tile 3', 'Tile 4']
    await page.route('**/panels/*/data*', async (route) => {
      const id = Number(new URL(route.request().url()).pathname.split('/').at(-2))
      const label = names[id - 1]
      await loading
      const headline = { ...HEADLINE, label, value: id === 3 ? null : HEADLINE.value }
      await route.fulfill({ json: { ...data('FY'), panel_id: id, title: label, type: 'figure', headline } })
    })
    await page.setViewportSize({ width, height: 852 })
    await page.goto('/companies/NKE')
    const stats = names.map((name) => page.getByRole('region', { name, exact: true }))
    for (const stat of stats) await expect(stat.getByRole('status')).toHaveText('Loading')
    await page.evaluate(() => document.fonts.ready)
    const boxes = () => Promise.all(stats.map((stat) => stat.boundingBox()))
    const before = await boxes()
    release()
    for (const stat of stats) await expect(stat.getByRole('button')).toBeVisible()
    await expect(stats[2].getByText('Data gaps')).toBeVisible()
    expect(await boxes()).toEqual(before)
  })

  test(`Arrange panel opens the chosen panel's editor at ${width}px`, async ({ page, baseURL }) => {
    await answerFromTheMocks(page, new URL(baseURL!).origin, { more: MORE_PANELS.slice(0, 1) })
    await page.setViewportSize({ width, height: 852 })
    await page.goto('/companies/NKE?period=quarterly')
    await page.getByRole('button', { name: 'Panel 2 actions' }).click()
    await page.getByRole('link', { name: 'Arrange panel' }).click()
    await expect(page).toHaveURL(/arrange\?period=quarterly#panel-2$/)
    await expect(page.getByRole('textbox', { name: 'Title' })).toHaveValue('Panel 2')
  })
}

test('both mobile triggers open the same company and Solidus destinations', async ({ page, baseURL }) => {
  await answerFromTheMocks(page, new URL(baseURL!).origin, { more: ON_EVERY_TAB })
  await page.setViewportSize({ width: 320, height: 720 })
  await page.goto('/companies/NKE#growth-returns')
  await expect(page.getByRole('button', { name: 'Growth & returns' })).toBeVisible()

  for (const name of ['Menu', 'Growth & returns']) {
    await page.getByRole('button', { name, exact: true }).click()
    const menu = page.getByRole('dialog', { name: 'Menu' })
    await expect(menu.getByRole('link', { name: 'Growth & returns' })).toHaveAttribute('aria-current', 'page')
    await expect(menu.getByRole('link', { name: 'Runs' })).toBeVisible()
    await expect(menu.getByRole('link', { name: 'Companies' })).toBeVisible()
    await expect(menu.getByRole('link', { name: 'Statements' })).toBeVisible()
    expect(await sidewaysScroll(page)).toBeLessThanOrEqual(0)
    await page.keyboard.press('Escape')
  }
})

test('changing one chart leaves its neighbour annual, including after reload', async ({ page, baseURL }) => {
  await answerFromTheMocks(page, new URL(baseURL!).origin, { more: [panel('trend', 2, 'Returns')] })
  await page.goto('/companies/NKE')
  const revenue = page.getByRole('group', { name: 'Revenue period' })
  const returns = page.getByRole('group', { name: 'Returns period' })
  await revenue.getByText('Quarterly').click()
  await expect(returns.getByLabel('Annual')).toBeChecked()
  await page.reload()
  await expect(revenue.getByLabel('Quarterly')).toBeChecked()
  await expect(returns.getByLabel('Annual')).toBeChecked()
})
