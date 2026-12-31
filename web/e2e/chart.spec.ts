import { expect, test, type Locator, type Page } from '@playwright/test'

import type { components } from '../src/api/schema'
import { NO_QUESTIONS, NO_RESEARCH, NO_UPDATE, answerFromTheMocks, tabTo } from './support.ts'

type Schemas = components['schemas']
type Panel = Schemas['PanelAnswer']
type Level = Panel['level']
type Named = { key: string; label: string; unit: string; axis?: string; at: (step: number) => number | null }

test.describe.configure({ mode: 'parallel' })

const YEARS = 12
const QUARTERS = 40

const wave = (middle: number, swing: number, pace: number) => (step: number) =>
  Math.round((middle + swing * Math.sin(step * pace)) * 100) / 100

const PANELS: { id: number; title: string; type: Panel['type']; stacked: boolean; series: Named[] }[] = [
  {
    id: 1,
    title: 'Revenue and margin',
    type: 'bar_line',
    stacked: false,
    series: [
      { key: 'revenue', label: 'Revenue', unit: 'USD', at: (step) => 27.8e9 + step * 1.7e9 },
      {
        key: 'income',
        label: 'Net income',
        unit: 'USD',
        at: (step) => (step % 7 === 3 ? -0.4e9 : 3.2e9 + step * 0.1e9),
      },
      { key: 'margin', label: 'Operating margin', unit: 'percent', axis: 'line', at: wave(12, 4, 0.9) },
    ],
  },
  {
    id: 2,
    title: 'Revenue by segment',
    type: 'bar',
    stacked: true,
    series: [
      { key: 'america', label: 'North America', unit: 'USD', at: (step) => 14e9 + step * 0.6e9 },
      { key: 'europe', label: 'Europe', unit: 'USD', at: (step) => 7e9 + step * 0.5e9 },
      { key: 'china', label: 'Greater China', unit: 'USD', at: (step) => (step === 2 ? null : 3e9 + step * 0.3e9) },
      { key: 'converse', label: 'Converse', unit: 'USD', at: (step) => (step % 5 === 4 ? -0.3e9 : 1.9e9) },
    ],
  },
  {
    id: 3,
    title: 'Returns',
    type: 'line',
    stacked: false,
    series: [
      { key: 'roic', label: 'ROIC', unit: 'percent', at: wave(24, 9, 0.8) },
      { key: 'roe', label: 'ROE', unit: 'percent', at: wave(26, 9, 0.7) },
      { key: 'eps', label: 'Diluted EPS', unit: 'USD per share', at: wave(2.4, 1.3, 0.6) },
    ],
  },
]

const COMPANY: Schemas['CompanyEntry'] = {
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
}

const sizes = { glance: { w: 3 }, trend: { w: 6 }, all_data: { w: 12 } }

const layout = (level: Level): Schemas['LayoutAnswer'] => ({
  company: 'NKE',
  template: { id: 1, name: 'Standard', is_default: true },
  grid: { columns: 12 },
  latest_periods: { FY: null, Q: null },
  tabs: [{ key: 'overview', label: 'Overview' }],
  panels: PANELS.map<Panel>(({ id, title, type, stacked }) => ({
    id,
    key: `panel_${id}`,
    type,
    title,
    level: id === 1 ? level : 'trend',
    tab: 'overview',
    basis: 'switches',
    sizes,
    series: [],
    stacked,
    table: null,
    argument: null,
    origin: 'template',
    hidden: false,
    broken: null,
  })),
  hidden: [],
  defaults: [],
  more: 0,
})

function periods(quarterly: boolean): Schemas['PanelDataAnswer']['periods'] {
  return Array.from({ length: quarterly ? QUARTERS : YEARS }, (_, step) => {
    const year = quarterly ? 2017 + Math.floor(step / 4) : 2015 + step
    const quarter = quarterly ? (step % 4) + 1 : null
    const label = quarter ? `FY${year} Q${quarter}` : `FY${year}`
    return { fiscal_year: year, fiscal_quarter: quarter, period_end: null, label, after_transition: null }
  })
}

function textOf(value: number, unit: string) {
  if (unit === 'percent') return `${value.toFixed(1)}%`
  return unit === 'USD' ? (value / 1e6).toLocaleString('en-US') : value.toFixed(2)
}

function data(id: number, periodType: string): Schemas['PanelDataAnswer'] {
  const panel = PANELS.find((each) => each.id === id)!
  const shown = periods(periodType === 'Q')
  return {
    panel_id: id,
    company: 'NKE',
    type: panel.type,
    title: panel.title,
    period_type: periodType,
    follows_period_switch: true,
    periods: shown,
    more_periods: 0,
    series: panel.series.map(({ key, label, unit, axis = null, at }) => ({
      key,
      label,
      unit,
      axis,
      role: null,
      figure: null,
      missing: null,
      points: shown.map((_, step) => {
        const value = at(step)
        return value === null
          ? { value, status: 'not_reported', text: 'not reported' }
          : { value, status: 'resolved', text: textOf(value, unit) }
      }),
    })),
    headline: null,
    members: null,
    table: null,
    gap: null,
    unavailable: null,
  }
}

async function openCompany(page: Page, baseURL: string, { width = 1440, quarterly = false, market = false, overview = false } = {}) {
  let level: Level = 'trend'
  const saved = { levels: 0 }
  const days = Array.from({ length: 300 }, (_, i) => new Date(Date.UTC(2025, 0, i + 1)).toISOString().slice(0, 10))
  const indicator = {
    address: { company: 'NKE', source: 'line_item', name: 'revenue', period_type: 'Q' },
    label: 'Revenue',
    unit: 'USD',
  }
  const mocks = {
    'GET /api/tables/price_history': () => ({
      rows: market
        ? [
            {
              source: 'Example',
              history: {
                days,
                close: days.map((_, i) => 50 + Math.sin(i / 10)),
                change_pct: -1,
                performance: {
                  '1d': { start: 298, change_pct: -1 },
                  '5d': { start: 294, change_pct: 2.45 },
                  '1m': { start: 269, change_pct: 0 },
                  all: { start: 0, change_pct: 3010 },
                },
                low: 49,
                high: 51,
                averages: { 20: days.map(() => 50), 50: days.map(() => 49.5) },
              },
            },
          ]
        : [],
    }),
    'GET /api/companies/NKE/figures': () => [
      { ...indicator, label: 'Net income', address: { ...indicator.address, name: 'net_income' } },
      indicator,
    ],
    'POST /api/figures/resolve': () => ({ ...indicator, points: [{ period_end: days[200], value: 123000000 }] }),
    'GET /api/companies': () => [COMPANY],
    'GET /api/companies/NKE': () => ({ ...COMPANY, gaps: { groups: [] }, waiting: [], year_end_changes: [] }),
    'GET /api/runs': () => ({ runs: [], more: 0 }),
    'GET /api/tables/peer_links': () => ({ rows: [] }),
    'GET /api/companies/NKE/research': () => NO_RESEARCH,
    'GET /api/companies/NKE/quarter-update': () => NO_UPDATE,
    'GET /api/companies/NKE/thread': () => NO_QUESTIONS,
    'GET /api/companies/NKE/layout': () => {
      const result = layout(level)
      if (overview) {
        result.panels[0].key = 'revenue_and_margins'
        result.panels[1].key = 'cash_and_long_term_debt'
      }
      return result
    },
    'PUT /api/companies/NKE/layout': () => {
      saved.levels += 1
      return layout((level = 'all_data'))
    },
    ...Object.fromEntries(
      PANELS.map(({ id }) => [
        `GET /api/companies/NKE/panels/${id}/data`,
        (url: URL) => {
          const result = data(id, url.searchParams.get('period_type')!)
          if (overview && id === 1) result.conversion = [
            { label: 'Revenue', start: 0, end: 100e6, amount: 100e6, subtotal: true },
            { label: 'Cost of sales', start: 100e6, end: 40e6, amount: -60e6, subtotal: false },
            { label: 'Gross profit', start: 0, end: 40e6, amount: 40e6, subtotal: true },
            { label: 'Operating expenses', start: 40e6, end: 20e6, amount: -20e6, subtotal: false },
            { label: 'Operating income', start: 0, end: 20e6, amount: 20e6, subtotal: true },
            { label: 'Tax & other', start: 20e6, end: 10e6, amount: -10e6, subtotal: false },
            { label: 'Net income', start: 0, end: 10e6, amount: 10e6, subtotal: true },
          ]
          if (overview && id === 2) result.valuations = result.periods.map(({ fiscal_year: year }, index) => ({
            year, close_date: year + '-12-30', market_cap: 10e9, revenue: 4e9, net_income: 500e6,
            pe: 31 - index, ps: 8 - index / 2, capital: [
              { label: 'Market cap', start: 0, end: 10e9, amount: 10e9, subtotal: true },
              { label: 'Debt', start: 10e9, end: 13e9, amount: 3e9, subtotal: false },
              { label: 'Cash & equivalents', start: 13e9, end: 11e9, amount: -2e9, subtotal: false },
              { label: 'Enterprise value', start: 0, end: 11e9, amount: 11e9, subtotal: true },
            ],
          }))
          return result
        },
      ]),
    ),
  }
  await answerFromTheMocks(page, new URL(baseURL).origin, mocks)
  await page.setViewportSize({ width, height: 900 })
  await page.goto(`/companies/NKE${quarterly ? '?period=quarterly' : ''}`)
  await expect(page.getByRole('slider', { name: /^Chart of/ })).toHaveCount(PANELS.length + Number(overview))
  return saved
}

const region = (page: Page, title: string) => page.getByRole('region', { name: title, exact: true })
const plotOf = (inside: Locator) => inside.getByRole('slider', { name: /^Chart of/ })

/** The labels, period ticks and axis numbers of a plot that cover each other, by their boxes on the screen. */
const overlaps = (plot: Locator) =>
  plot.evaluate((element) => {
    const nodes = [
      ...element.querySelectorAll('[data-mark-label], [data-period-tick], .recharts-yAxis-tick-labels text'),
    ]
    const boxes = nodes.map((node) => ({ text: node.textContent, box: node.getBoundingClientRect() }))
    return boxes.flatMap(({ text, box }, index) =>
      boxes
        .slice(index + 1)
        .filter(
          ({ box: other }) =>
            box.left < other.right && other.left < box.right && box.top < other.bottom && other.top < box.bottom,
        )
        .map((other) => `${text} × ${other.text}`),
    )
  })

const latestLabels = (plot: Locator) => plot.locator('[data-mark-label].font-semibold').count()

for (const width of [390, 1440]) {
  for (const quarterly of [false, true]) {
    for (const { title, series } of PANELS) {
      test(`${title}: no label covers another at ${width} px, ${quarterly ? 'quarterly' : 'annual'}`, async ({
        page,
        baseURL,
      }) => {
        await openCompany(page, baseURL!, { width, quarterly })
        const panel = region(page, title)
        const found: string[] = []

        for (const off of [null, ...series.map((each) => each.label)]) {
          const entry = off && panel.locator('.chart-frame').getByRole('button', { name: new RegExp(`^${off}(?: |$)`) })
          if (entry) await entry.click()
          for (const action of ['f', '=', '=', '=', '-']) {
            const before = Number(await plotOf(panel).getAttribute('aria-valuemax'))
            const total = quarterly ? 40 : 12
            const periodsShown = action === 'f' ? total : action === '=' ? Math.round(before / 2) : before * 2
            await plotOf(panel).press(action)
            await expect(plotOf(panel)).toHaveAttribute('aria-valuemax', String(periodsShown))
            const where = `without ${off ?? 'none'}, ${action}`
            found.push(...(await overlaps(plotOf(panel))).map((pair) => `${where}: ${pair}`))
            if (width === 390) {
              await expect(panel.locator('[data-series-value]')).toHaveCount(series.length - Number(!!off))
            } else if ((await latestLabels(plotOf(panel))) === 0) found.push(`${where}: no latest label`)
          }
          if (entry) await entry.click()
        }

        expect(found).toEqual([])
      })
    }
  }
}

test('series, range and exact values work by keyboard', async ({ page, baseURL }) => {
  await openCompany(page, baseURL!)
  const panel = region(page, 'Revenue and margin')
  const revenue = panel.getByRole('button', { name: /^Revenue \(/ })

  await tabTo(page, revenue)
  await page.keyboard.press('Space')
  await expect(revenue).toHaveAttribute('aria-pressed', 'false')
  await tabTo(page, panel.getByRole('button', { name: 'Show all' }))
  await page.keyboard.press('Enter')
  await expect(revenue).toHaveAttribute('aria-pressed', 'true')
  await expect(revenue).toBeFocused()

  const tip = panel.locator('[data-exact-values]')
  await tabTo(page, plotOf(panel))
  await expect(tip).toContainText('FY2026')
  await page.keyboard.press('ArrowLeft')
  await expect(tip).toContainText('FY2025')
  await expect(plotOf(panel)).toHaveAttribute('aria-valuetext', /^FY2025: Revenue 44,800 USD millions; /)
  await page.keyboard.press('Escape')
  await expect(tip).toHaveCount(0)

  await page.keyboard.press('PageUp')
  await expect(plotOf(panel)).toHaveAccessibleName(/FY2021 – FY2025/)
  await page.keyboard.press('PageDown')
  await expect(plotOf(panel)).toHaveAccessibleName(/FY2022 – FY2026/)
})

async function drag(page: Page, plot: Locator, across: number) {
  await plot.scrollIntoViewIfNeeded()
  const box = (await plot.boundingBox())!
  const from = { x: box.x + box.width / 2, y: box.y + box.height / 2 }
  await page.mouse.move(from.x, from.y)
  await page.mouse.down()
  await page.mouse.move(from.x + across, from.y, { steps: 5 })
  await page.mouse.up()
}

test('the larger view shares the settings, and a drag never changes the level', async ({ page, baseURL }) => {
  const saved = await openCompany(page, baseURL!)
  const panel = region(page, 'Revenue and margin')
  const opener = panel.getByRole('button', { name: 'Larger view' })
  const larger = page.getByRole('dialog', { name: 'Revenue and margin' })

  await opener.click()
  expect(await larger.boundingBox()).toEqual({ x: 0, y: 0, ...page.viewportSize() })
  await larger.getByRole('button', { name: 'Data table' }).click()
  await expect(larger.getByRole('table')).toBeVisible()
  await larger.getByRole('button', { name: 'Hide table' }).click()
  await expect(larger.getByRole('table')).toHaveCount(0)
  await plotOf(larger).press('-')
  await expect(larger).toBeVisible()
  expect(await overlaps(plotOf(larger))).toEqual([])
  await drag(page, plotOf(larger), 120)
  await expect(larger.locator('[data-exact-values]')).toHaveCount(0)
  const panned = await plotOf(larger).getAttribute('aria-label')
  expect(panned).not.toContain('FY2017 – FY2026')
  await expect(larger).toBeVisible()
  await page.keyboard.press('Escape')
  await expect(larger).toBeHidden()
  await expect(opener).toBeFocused()
  await expect(plotOf(panel)).toHaveAccessibleName(panned!)
  expect(saved.levels).toBe(0)

  await drag(page, plotOf(panel), 120)
  expect(saved.levels).toBe(0)
  await expect(panel.locator('[data-exact-values]')).toHaveCount(0)
})

test('hover keeps the popup inside the chart and its pointer on the period', async ({ page, baseURL }) => {
  await openCompany(page, baseURL!)
  const plot = plotOf(region(page, 'Revenue and margin'))
  await plot.scrollIntoViewIfNeeded()
  const bounds = (await plot.boundingBox())!
  const area = (await plot.locator('[data-plot-area]').boundingBox())!
  for (const index of [0, 2, 4]) {
    const x = area.x + area.width * (index + 0.5) / 5
    await page.mouse.move(x, area.y + 30)
    const popup = plot.locator('[data-exact-values]')
    await expect(popup).toContainText('FY' + (2022 + index))
    const box = (await popup.boundingBox())!
    const pointer = await popup.evaluate((node) => parseFloat(getComputedStyle(node, '::after').left))
    expect(Math.abs(box.x + pointer - x)).toBeLessThan(2)
    expect(box.x).toBeGreaterThanOrEqual(bounds.x)
    expect(box.x + box.width).toBeLessThanOrEqual(bounds.x + bounds.width + 1)
    expect(Math.abs(box.y + box.height + 8 - area.y - area.height)).toBeLessThan(2)
  }
  await page.mouse.move(0, 0)
  await expect(plot.locator('[data-exact-values]')).toHaveCount(0)
})

test.describe('by touch', () => {
  test.use({ hasTouch: true, isMobile: true })

  test('sliding along the axis inspects each year without moving the range', async ({ page, baseURL }) => {
    await openCompany(page, baseURL!, { width: 390 })
    const plot = plotOf(region(page, 'Revenue and margin'))
    await plot.scrollIntoViewIfNeeded()
    const area = (await plot.locator('[data-plot-area]').boundingBox())!
    const touch = await page.context().newCDPSession(page)
    for (const index of [0, 2, 4]) {
      const x = area.x + area.width * (index + 0.5) / 5
      await touch.send('Input.dispatchTouchEvent', {
        type: index === 0 ? 'touchStart' : 'touchMove',
        touchPoints: [{ x, y: area.y + area.height + 10 }],
      })
      const badge = plot.locator('[data-exact-values]')
      await expect(badge).toHaveText('FY' + (2022 + index))
      const box = (await badge.boundingBox())!
      expect(Math.abs(box.x + box.width / 2 - x)).toBeLessThan(2)
    }
    await touch.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] })
    await expect(plot).toHaveAccessibleName(/FY2022 – FY2026/)
  })

  test('the legend follows a tap without obscuring the plot, then resets with the range', async ({ page, baseURL }) => {
    await openCompany(page, baseURL!, { width: 320 })
    const panel = region(page, 'Revenue and margin')
    const plot = plotOf(panel)
    const revenue = panel.getByRole('button', { name: /^Revenue [$]/ })

    await expect(revenue).toContainText('$46,500M')
    await expect(plot.locator('[data-period-tick]')).toHaveText(['2022', '2023', '2024', '2025', '2026'])
    await plot.locator('[data-plot-area]').evaluate((node) => node.scrollIntoView({ block: 'center' }))
    const box = (await plot.locator('[data-plot-area]').boundingBox())!
    await page.touchscreen.tap(box.x + box.width / 2, box.y + box.height / 2)

    const readout = panel.locator('[data-exact-values]')
    await expect(readout).toContainText('FY2024')
    await expect(revenue).toContainText('$43,100M')
    expect((await readout.boundingBox())!.y).toBeGreaterThanOrEqual(box.y + box.height)
    await panel.getByRole('button', { name: '3Y' }).tap()
    await expect(plot).toHaveAttribute('aria-valuemax', '3')
    await expect(revenue).toContainText('$46,500M')
    await panel.getByRole('button', { name: 'All', exact: true }).tap()
    await expect(plot).toHaveAttribute('aria-valuemax', '12')
  })

  test('a tap shows a period, and a vertical swipe scrolls the page', async ({ page, baseURL }) => {
    await openCompany(page, baseURL!, { width: 390 })
    const panel = region(page, 'Returns')
    const plot = plotOf(panel)
    await plot.scrollIntoViewIfNeeded()
    const box = (await plot.boundingBox())!

    await page.touchscreen.tap(box.x + box.width / 2, box.y + box.height / 2)
    await expect(panel.locator('[data-exact-values]')).toContainText('FY2024')

    const touch = await page.context().newCDPSession(page)
    const [x, y] = [box.x + box.width / 2, box.y + box.height / 2]
    const before = await page.evaluate(() => window.scrollY)
    await touch.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [{ x, y }] })
    for (const moved of [20, 50, 90, 130]) {
      await touch.send('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: [{ x, y: y + moved }] })
    }
    await touch.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] })
    await expect.poll(() => page.evaluate(() => window.scrollY)).toBeLessThan(before)
    await expect(panel.locator('[data-exact-values]')).toHaveCount(0)
  })
})

for (const width of [320, 1440]) {
  test('full chart pans, zooms and combines price with fundamentals at ' + width, async ({ page, baseURL }) => {
    await openCompany(page, baseURL!, { width, market: true })
    await expect(page.getByText('Net income (TTM)')).toBeVisible()
    const performance = page.getByRole('group', { name: 'Price performance' })
    const daily = performance.getByRole('button', { name: '1 day -1.00%' })
    await daily.click()
    await expect(daily).toHaveAttribute('aria-pressed', 'true')
    const overview = page.getByRole('slider', { name: 'Daily closing price' })
    await expect(overview).toHaveAttribute('aria-valuemax', '2')
    await performance.getByRole('button', { name: '5 days +2.45%' }).click()
    await expect(overview).toHaveAttribute('aria-valuemax', '6')
    await overview.press('0')
    await expect(performance.locator('[aria-pressed=true]')).toHaveCount(0)
    const opener = page.getByRole('button', { name: 'Full chart' })
    await opener.click()
    const full = page.getByRole('dialog', { name: 'NKE · Full chart' })
    const plot = full.getByRole('slider', { name: 'Daily closing price' })
    await plot.press('Home')
    await expect(plot).toHaveAttribute('aria-valuenow', '1')
    await plot.press('ArrowRight')
    await expect(plot).toHaveAttribute('aria-valuenow', '2')
    await plot.hover()
    const position = await plot.getAttribute('aria-valuenow')
    const before = await plot.getAttribute('aria-valuetext')
    await plot.dispatchEvent('wheel', { deltaX: -100 })
    await expect(plot).toHaveAttribute('aria-valuenow', position!)
    await expect(plot).not.toHaveAttribute('aria-valuetext', before!)
    await expect(full.getByRole('slider')).toHaveCount(1)
    await expect(full.getByRole('button', { name: /Earlier|Later|Latest|Zoom|Fit all/ })).toHaveCount(0)
    await plot.dispatchEvent('wheel', { deltaY: -30, ctrlKey: true, clientX: 120 })
    await expect(plot).not.toHaveAttribute('aria-valuemax', '252')
    await plot.press('f')
    await full.getByRole('button', { name: 'Indicators' }).click()
    await page.getByLabel('20-day moving average').check()
    await page.getByLabel('50-day moving average').check()
    await page.getByRole('searchbox').fill('Revenue')
    await page.getByLabel('Revenue · Quarterly · USD').check()
    await page.getByRole('dialog', { name: 'Indicators' }).getByRole('button', { name: 'Close' }).click()
    await expect(full.getByRole('slider')).toHaveCount(1)
    await expect(plot.locator('path[data-indicator]')).toHaveCount(1)
    await plot.press('End')
    await expect(plot).toHaveAttribute('aria-valuetext', /Revenue .*123M/)
    await plot.press('Home')
    await expect(plot).not.toHaveAttribute('aria-valuetext', /123M/)
    await plot.press('End')
    await plot.press('+')
    await plot.press('+')
    await expect(plot).toHaveAttribute('aria-valuetext', /123M/)
    await plot.press('f')
    await expect(full.getByRole('button', { name: /Remove .*moving average/ })).toHaveCount(2)
    expect(await full.locator('[data-dialog-body]').evaluate((node) => node.scrollWidth - node.clientWidth)).toBe(0)
    await full.getByRole('button', { name: 'Remove 20-day moving average' }).click()
    await full.getByRole('button', { name: 'Close', exact: true }).click()
    await expect(opener).toBeFocused()
    await expect(page.getByRole('slider', { name: 'Daily closing price' })).toHaveAttribute('aria-valuemax', '300')
    expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBe(0)
  })
}

test('embedded charts pan, pinch and reset directly on the plot', async ({ page, baseURL }) => {
  await openCompany(page, baseURL!)
  for (const { title } of PANELS) {
    const panel = region(page, title)
    const plot = plotOf(panel)
    await expect(panel.getByRole('button', { name: /Earlier|Later|Latest|Zoom|Fit all/ })).toHaveCount(0)
    await plot.hover()
    const original = await plot.getAttribute('aria-label')
    const box = (await plot.boundingBox())!
    await page.mouse.wheel(-box.width / 2, 0)
    await expect(plot).not.toHaveAttribute('aria-label', original!)
    await plot.dispatchEvent('wheel', { ctrlKey: true, deltaY: -40, clientX: box.x + box.width / 2 })
    await expect(plot).toHaveAttribute('aria-valuemax', '3')
    await plot.dblclick()
    await expect(plot).toHaveAttribute('aria-label', original!)
  }
})

test('save and reuse indicators from the overview without opening the full chart', async ({ page, baseURL }) => {
  await openCompany(page, baseURL!, { market: true })
  const choose = page.getByRole('button', { name: 'Indicators' })
  await choose.click()
  const picker = page.getByRole('dialog', { name: 'Indicators' })
  await picker.getByLabel('20-day moving average').check()
  await picker.getByText('Income statement', { exact: true }).click()
  await picker.getByLabel('Revenue · Quarterly · USD').check()
  await picker.getByText('Presets', { exact: true }).click()
  await picker.getByLabel('Preset name').fill('Earnings')
  await picker.getByRole('button', { name: 'Save' }).click()
  await expect(picker.getByRole('button', { name: 'Earnings', exact: true })).toBeVisible()
  await picker.getByRole('button', { name: 'Close' }).click()
  await expect(page.getByRole('button', { name: /Remove Revenue · Quarterly/ })).toBeVisible()
  await page.reload()
  await choose.click()
  await picker.getByText('Presets', { exact: true }).click()
  await picker.getByRole('button', { name: 'Earnings', exact: true }).click()
  await expect(page.getByRole('button', { name: 'Remove 20-day moving average' })).toBeVisible()
  await expect(page.getByRole('button', { name: /Remove Revenue · Quarterly/ })).toBeVisible()
  await choose.click()
  await picker.getByText('Presets', { exact: true }).click()
  await picker.getByRole('button', { name: 'Delete Earnings' }).click()
  await expect(picker.getByRole('button', { name: 'Earnings', exact: true })).toHaveCount(0)
})

test('applying a preset preserves overlay order and colors', async ({ page, baseURL }) => {
  await openCompany(page, baseURL!, { width: 1440, market: true })
  await page.getByRole('button', { name: 'Indicators' }).click()
  const search = page.getByRole('searchbox')
  for (const name of ['Revenue', 'Net income']) {
    await search.fill(name)
    await page.getByLabel(name + ' · Quarterly · USD').check()
  }
  await page.getByText('Presets', { exact: true }).click()
  await page.getByLabel('Preset name').fill('Earnings')
  await page.getByRole('button', { name: 'Save', exact: true }).click()
  await page.getByRole('button', { name: 'Earnings', exact: true }).click()
  const lines = page.locator('path[data-indicator]')
  await expect(lines).toHaveCount(2)
  await expect(lines.first()).toHaveAttribute('data-indicator', /^Revenue/)
  await expect(lines.first()).toHaveAttribute('stroke', 'var(--color-blue)')
})

test('inspect fundamentals alone and restore the same lines in the full chart', async ({ page, baseURL }) => {
  await openCompany(page, baseURL!, { market: true })
  await page.getByRole('button', { name: 'Indicators' }).click()
  await page.getByText('Income statement', { exact: true }).click()
  for (const name of ['Revenue', 'Net income']) await page.getByLabel(name + ' · Quarterly · USD').check()
  await page.getByRole('dialog', { name: 'Indicators' }).getByRole('button', { name: 'Close' }).click()
  const overview = page.getByRole('region', { name: 'Price overview' })
  const income = overview.locator('path[data-indicator^="Net income"]')
  const color = await income.getAttribute('stroke')

  await overview.getByRole('button', { name: 'Price', exact: true }).click()
  await overview.getByRole('button', { name: /^Revenue · Quarterly/ }).click()

  const plot = overview.getByRole('slider', { name: 'Indicators' })
  await expect(plot.locator('path')).toHaveCount(1)
  await expect(income).toHaveAttribute('stroke', color!)
  await expect(plot).not.toHaveAttribute('aria-valuetext', /Revenue/)
  await expect(overview.getByRole('button', { name: /^Net income · Quarterly/ })).toBeDisabled()
  await overview.getByRole('button', { name: 'Full chart' }).click()
  const full = page.getByRole('dialog')
  await expect(full.getByRole('button', { name: 'Price', exact: true })).toHaveAttribute('aria-pressed', 'false')
  await full.getByRole('button', { name: /^Revenue · Quarterly/ }).click()
  await expect(full.locator('path[data-indicator]')).toHaveCount(2)
  await full.getByRole('button', { name: 'Price', exact: true }).click()
  await expect(full.getByRole('slider', { name: 'Daily closing price' })).toBeVisible()
})

test('paired plots stay aligned when a legend wraps or a table opens', async ({ page, baseURL }) => {
  await openCompany(page, baseURL!, { width: 1024 })
  const left = region(page, PANELS[0].title)
  const right = region(page, PANELS[1].title)
  const aligned = async () => {
    const a = (await plotOf(left).boundingBox())!
    const b = (await plotOf(right).boundingBox())!
    expect(a.x).toBeLessThan(b.x)
    expect(a.y).toBe(b.y)
    expect(a.height).toBe(b.height)
  }

  const first = right.getByRole('button', { name: /^North America/ })
  const last = right.getByRole('button', { name: /^Converse/ })
  expect((await last.boundingBox())!.y).toBeGreaterThan((await first.boundingBox())!.y)
  await aligned()
  await first.click()
  await expect(left.getByRole('button', { name: 'Data table' })).toHaveCount(0)
  await aligned()
  await page.setViewportSize({ width: 390, height: 844 })
  for (const panel of [left, right]) {
    await expect(panel.getByRole('group', { name: 'Chart range' })).toBeVisible()
  }
  const a = (await plotOf(left).boundingBox())!
  const b = (await plotOf(right).boundingBox())!
  expect(b.x).toBe(a.x)
  expect(b.y).toBeGreaterThan(a.y + a.height)
})

test('overview pairs profit and capital bridges with trends and shows annual estimates', async ({ page, baseURL }) => {
  await openCompany(page, baseURL!, { overview: true })
  const profit = page.getByRole('region', { name: 'Revenue to net income' })
  await expect(profit).toContainText('−$60M')
  expect(await profit.locator('ol').evaluate((list) => list.scrollHeight <= list.clientHeight)).toBe(true)
  await expect(page.getByRole('region', { name: 'Capital structure' })).toContainText('$11.0B')
  await expect(page.getByRole('region', { name: 'Valuation summary' })).toContainText('20.00×')
  const ratios = page.getByRole('region', { name: 'Valuation ratios' })
  await ratios.getByRole('button', { name: 'Expand valuation ratios' }).click()
  const dialog = page.getByRole('dialog')
  await dialog.getByRole('button', { name: 'Data table' }).click()
  await expect(dialog.getByRole('table')).toContainText('2.50×')
  await page.keyboard.press('Escape')
  await page.setViewportSize({ width: 320, height: 800 })
  await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth)).toBe(320)
})

test('switching a paired overview chart keeps keyboard focus through loading', async ({ page, baseURL }) => {
  await openCompany(page, baseURL!, { overview: true })
  let release!: () => void
  const pending = new Promise<void>((resolve) => (release = resolve))
  await page.route('**/panels/1/data*', async (route) => {
    await pending
    await route.fallback()
  })
  const panel = region(page, 'Revenue and margin')
  const quarterly = panel.getByRole('radio', { name: 'Quarterly' })
  await panel.getByRole('radio', { name: 'Annual' }).press('ArrowRight')
  await expect(panel.getByText('Loading')).toBeAttached()
  await expect(quarterly).toBeFocused()
  release()
  await expect(page.getByRole('region', { name: 'Revenue to net income' })).toBeVisible()
  await expect(quarterly).toBeFocused()
})

for (const width of [320, 390, 1440]) {
  test('stacked indicators share the price timeline at ' + width, async ({ page, baseURL }) => {
    await openCompany(page, baseURL!, { width, market: true })
    await page.getByRole('button', { name: 'Full chart' }).click()
    const full = page.getByRole('dialog', { name: 'NKE · Full chart' })
    await expect(full.getByRole('group', { name: 'Indicator layout' })).toHaveCount(0)
    await full.getByRole('button', { name: 'Indicators' }).click()
    await page.getByLabel('20-day moving average').check()
    await page.getByText('Income statement', { exact: true }).click()
    await page.getByLabel('Revenue · Quarterly · USD').check()
    await page.getByRole('dialog', { name: 'Indicators' }).getByRole('button', { name: 'Close' }).click()

    const panes = full.getByRole('slider')
    await expect(panes).toHaveCount(1)
    const color = await full.locator('path[data-indicator]').getAttribute('stroke')
    await full.getByText('Stacked', { exact: true }).click()
    await expect(panes).toHaveCount(3)
    const widths = await panes.evaluateAll((plots) => plots.map((plot) => {
      const { x, width } = plot.getBoundingClientRect()
      return [x, width]
    }))
    expect(widths).toEqual([widths[0], widths[0], widths[0]])
    await expect(panes.last().locator('path[data-indicator]')).toHaveAttribute('stroke', color!)
    await panes.nth(1).press('Home')
    for (const pane of await panes.all()) await expect(pane).toHaveAttribute('aria-valuenow', '1')
    await panes.last().press('End')
    await expect(panes.last()).toHaveAttribute('aria-valuetext', /123M/)
    await panes.last().press('+')
    for (const pane of await panes.all()) await expect(pane).toHaveAttribute('aria-valuemax', '126')
    await panes.nth(1).hover()
    const guides = await full.locator('[data-inspected]').evaluateAll((nodes) => nodes.map((n) => n.getBoundingClientRect().x))
    expect(guides).toEqual([guides[0], guides[0], guides[0]])
    expect(await full.locator('[data-dialog-body]').evaluate((node) => node.scrollWidth - node.clientWidth)).toBe(0)
    await full.getByRole('button', { name: /^20-day moving average/ }).click()
    await expect(panes).toHaveCount(2)
    await full.getByText('Overlay', { exact: true }).click()
    await expect(panes).toHaveCount(1)
    await expect(panes).toHaveAttribute('aria-valuemax', '126')
    await expect(full.getByRole('button', { name: '20-day moving average', exact: true })).toHaveAttribute('aria-pressed', 'false')
  })
}

test.describe('stacked charts by touch', () => {
  test.use({ hasTouch: true, isMobile: true })

  test('tapping different panes updates one shared date', async ({ page, baseURL }) => {
    await openCompany(page, baseURL!, { width: 390, market: true })
    await page.getByRole('button', { name: 'Indicators' }).tap()
    await page.getByLabel('20-day moving average').check()
    await page.getByRole('dialog', { name: 'Indicators' }).getByRole('button', { name: 'Close' }).tap()
    await page.getByRole('button', { name: 'Full chart' }).tap()
    const full = page.getByRole('dialog', { name: 'NKE · Full chart' })
    await full.getByText('Stacked', { exact: true }).tap()
    const panes = full.getByRole('slider')

    for (const i of [0, 1]) {
      const box = (await panes.nth(i).boundingBox())!
      await page.touchscreen.tap(box.x + box.width * (i ? 0.75 : 0.25), box.y + box.height / 2)
      await expect(full.locator('[data-inspected]')).toHaveCount(2)
      for (const plot of await panes.all()) await expect(plot).toHaveAttribute('aria-valuenow', i ? '189' : '64')
    }
  })
})
