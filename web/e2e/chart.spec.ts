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

async function openCompany(page: Page, baseURL: string, { width = 1440, quarterly = false } = {}) {
  let level: Level = 'trend'
  const saved = { levels: 0 }
  const mocks = {
    'GET /api/companies': () => [COMPANY],
    'GET /api/companies/NKE': () => ({ ...COMPANY, gaps: { groups: [] }, waiting: [], year_end_changes: [] }),
    'GET /api/runs': () => ({ runs: [], more: 0 }),
    'GET /api/tables/peer_links': () => ({ rows: [] }),
    'GET /api/companies/NKE/research': () => NO_RESEARCH,
    'GET /api/companies/NKE/quarter-update': () => NO_UPDATE,
    'GET /api/companies/NKE/thread': () => NO_QUESTIONS,
    'GET /api/companies/NKE/layout': () => layout(level),
    'PUT /api/companies/NKE/layout': () => {
      saved.levels += 1
      return layout((level = 'all_data'))
    },
    ...Object.fromEntries(
      PANELS.map(({ id }) => [
        `GET /api/companies/NKE/panels/${id}/data`,
        (url: URL) => data(id, url.searchParams.get('period_type')!),
      ]),
    ),
  }
  await answerFromTheMocks(page, new URL(baseURL).origin, mocks)
  await page.setViewportSize({ width, height: 900 })
  await page.goto(`/companies/NKE${quarterly ? '?period=quarterly' : ''}`)
  await expect(page.getByRole('button', { name: /^Chart range/ })).toHaveCount(PANELS.length)
  return saved
}

const region = (page: Page, title: string) => page.getByRole('region', { name: title, exact: true })
const plotOf = (inside: Locator) => inside.getByRole('slider', { name: /^Chart of/ })
const rangeOf = (inside: Locator) => inside.getByRole('button', { name: /^Chart range/ })

async function choose(inside: Locator, preset: string) {
  await rangeOf(inside).click()
  await inside.page().getByRole('dialog', { name: 'Chart range' }).getByText(preset, { exact: true }).click()
  await inside.page().getByRole('button', { name: 'Apply range' }).click()
}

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
          const entry = off && panel.getByRole('button', { name: new RegExp(`^${off}(?: [(]|$)`) })
          if (entry) await entry.click()
          for (const [preset, years] of [
            ['1Y', 1],
            ['3Y', 3],
            ['5Y', 5],
            ['10Y', 10],
            ['All', 12],
          ] as const) {
            await choose(panel, preset)
            const periodsShown = quarterly ? Math.min(years, 10) * 4 : years
            await expect(plotOf(panel)).toHaveAttribute('aria-valuemax', String(periodsShown))
            const where = `without ${off ?? 'none'}, ${preset}`
            found.push(...(await overlaps(plotOf(panel))).map((pair) => `${where}: ${pair}`))
            if ((await latestLabels(plotOf(panel))) === 0) found.push(`${where}: no latest label`)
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

  await tabTo(page, rangeOf(panel))
  await page.keyboard.press('Enter')
  const dialog = page.getByRole('dialog', { name: 'Chart range' })
  await tabTo(page, dialog.getByRole('radio', { name: '5Y' }))
  await page.keyboard.press('ArrowLeft')
  await expect(dialog.getByRole('radio', { name: '3Y' })).toBeChecked()
  await page.keyboard.press('Escape')
  await expect(dialog).toBeHidden()
  await expect(rangeOf(panel)).toBeFocused()
  await expect(rangeOf(panel)).toHaveText(/FY2022 – FY2026/)

  await page.keyboard.press('Enter')
  await tabTo(page, dialog.getByRole('radio', { name: '5Y' }))
  await page.keyboard.press('ArrowLeft')
  await expect(dialog.getByRole('radio', { name: '3Y' })).toBeChecked()
  await tabTo(page, dialog.getByRole('button', { name: 'Apply range' }))
  await page.keyboard.press('Enter')
  await expect(rangeOf(panel)).toHaveText(/FY2024 – FY2026/)
  await expect(rangeOf(panel)).toBeFocused()
})

test('the range opens again at once after Escape', async ({ page, baseURL }) => {
  await openCompany(page, baseURL!)
  const panel = region(page, 'Revenue and margin')
  const dialog = page.getByRole('dialog', { name: 'Chart range' })
  await rangeOf(panel).click()
  await expect(dialog).toBeVisible()

  await page.keyboard.press('Escape')
  await page.keyboard.press('Enter')

  await expect(dialog.getByRole('radio', { name: '3Y' })).toBeVisible()
  await page.keyboard.press('Escape')
  await expect(dialog).toBeHidden()
  await expect(rangeOf(panel)).toBeFocused()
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
  expect((await plotOf(larger).boundingBox())!.height).toBeCloseTo(414)
  await choose(larger, '10Y')
  await expect(larger).toBeVisible()
  expect(await overlaps(plotOf(larger))).toEqual([])
  await drag(page, plotOf(larger), 120)
  await expect(larger.locator('[data-exact-values]')).toHaveCount(0)
  await rangeOf(larger).click()
  await page.keyboard.press('Escape')
  await expect(page.getByRole('dialog', { name: 'Chart range' })).toBeHidden()
  await expect(larger).toBeVisible()
  await page.keyboard.press('Escape')
  await expect(larger).toBeHidden()
  await expect(opener).toBeFocused()
  await expect(rangeOf(panel)).toHaveText(/FY2017 – FY2026/)
  expect(saved.levels).toBe(0)

  await drag(page, plotOf(panel), 120)
  expect(saved.levels).toBe(0)
  await expect(panel.locator('[data-exact-values]')).toHaveCount(0)
})

test.describe('by touch', () => {
  test.use({ hasTouch: true, isMobile: true })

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
