import { expect, test, type Page } from '@playwright/test'

import type { components } from '../src/api/schema'
import { LOADED, NO_QUESTIONS, NO_RESEARCH, NO_UPDATE, answerFromTheMocks, sidewaysScroll } from './support.ts'

type Schemas = components['schemas']
type Line = Schemas['PanelLine']

const sizes = { glance: { w: 3 }, trend: { w: 6 }, all_data: { w: 12 } }

const panel = (id: number, title: string, changes: Partial<Schemas['PanelAnswer']> = {}): Schemas['PanelAnswer'] => ({
  id,
  key: title.toLowerCase().replaceAll(' ', '_'),
  type: 'built_table',
  title,
  level: 'trend',
  tab: 'statements',
  basis: 'annual',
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

const PANELS = [
  panel(1, 'Revenue', { tab: 'overview', basis: 'switches' }),
  panel(2, 'Debt and cash', { tab: 'cash-debt' }),
  panel(3, 'Income statement'),
  panel(4, 'Balance sheet'),
]

const line = (panelId: number, label: string, changes: Partial<Line> = {}): Line => {
  const { tab, title } = PANELS.find((each) => each.id === panelId)!
  return {
    panel_id: panelId,
    tab,
    panel: title,
    label,
    kind: 'row',
    key: null,
    row: null,
    abbreviations: [],
    annual_only: true,
    ...changes,
  }
}

const NAMES = Array.from({ length: 30 }, (_, place) => `Line ${place + 1}`)
const EPS = 'Diluted earnings per share'
const INCOME = [...NAMES, EPS]
const BALANCE = [...NAMES, 'Total debt']

const LINES = [
  line(2, 'Total debt', { kind: 'series', key: 'total_debt' }),
  line(3, EPS, { row: INCOME.indexOf(EPS), abbreviations: ['eps'] }),
  line(4, 'Total debt', { row: BALANCE.indexOf('Total debt') }),
]

const data = (id: number, names: string[]): Schemas['PanelDataAnswer'] => ({
  panel_id: id,
  company: 'NKE',
  type: 'built_table',
  title: PANELS[id - 1].title,
  period_type: 'FY',
  follows_period_switch: false,
  periods: [],
  more_periods: 0,
  series: [],
  headline: null,
  members: null,
  table: {
    name: id === 3 ? 'income_statement' : 'statement',
    title: PANELS[id - 1].title,
    columns: ['', 'FY2025', 'FY2026'],
    rows: names.map((name) => ({
      figure: null,
      cells: [
        { text: name, value: null, unit: null },
        { text: '1', value: 1000000, unit: 'USD' },
        { text: '2', value: 2000000, unit: 'USD' },
      ],
    })),
    preview_rows: [0, 1, 2].filter((place) => place < names.length),
    notes: id === 3 ? ['The fiscal year end moved from September to December.'] : [],
  },
  gap: null,
  gap_notes: id === 4 ? [{ text: 'Total debt: not found in FY2026', fiscal_years: [2026], kind: 'line_item' }] : [],
  unavailable: null,
})

const open = (page: Page, origin: string) =>
  answerFromTheMocks(page, origin, {
    'GET /api/companies/NKE': () => ({
      ticker: 'NKE',
      name: 'NIKE, Inc.',
      ...LOADED,
      jobs: [],
      warning: null,
      gaps: { groups: [] },
      waiting: [],
      year_end_changes: [],
    }),
    'GET /api/runs': () => ({ runs: [], more: 0 }),
    'GET /api/companies/NKE/research': () => NO_RESEARCH,
    'GET /api/companies/NKE/quarter-update': () => NO_UPDATE,
    'GET /api/companies/NKE/thread': () => NO_QUESTIONS,
    'GET /api/companies': () => [],
    'GET /api/companies/NKE/layout': () => ({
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
      panels: PANELS,
      hidden: [],
      defaults: [],
      more: 0,
    }),
    'GET /api/companies/NKE/layout/lines': () => ({ company: 'NKE', lines: LINES, more: 0 }),
    'GET /api/companies/NKE/panels/1/data': () => data(1, ['Revenue']),
    'GET /api/companies/search': () => [],
    'GET /api/companies/NKE/panels/2/data': () => data(2, ['Total debt']),
    'GET /api/companies/NKE/panels/3/data': () => data(3, INCOME),
    'GET /api/companies/NKE/panels/4/data': () => data(4, BALANCE),
  })

async function search(page: Page, query: string) {
  await page.getByRole('button', { name: 'Search companies and figures' }).press('Enter')
  const field = page.getByRole('searchbox', { name: 'Company, ticker or figure' })
  await expect(field).toBeFocused()
  await page.keyboard.type(query)
  return page.getByRole('dialog', { name: 'Search companies and figures' })
}

/** The element stands under the bar of tabs and inside the window. */
async function expectClearOfTheBar(page: Page, name: RegExp) {
  const target = page.getByRole('row', { name })
  await expect(target).toBeFocused()
  await expect(target).toBeInViewport({ ratio: 1 })
  if (page.viewportSize()!.width >= 1001) return
  const bar = (await page.getByRole('button', { name: 'Statements', exact: true }).boundingBox())!
  expect((await target.boundingBox())!.y).toBeGreaterThanOrEqual(bar.y + bar.height)
}

for (const { width, height } of [
  { width: 1440, height: 900 },
  { width: 390, height: 844 },
]) {
  test(`finds total debt, eps and a statement row by keyboard, ${width} wide`, async ({ page, baseURL }) => {
    const { elsewhere, unmocked } = await open(page, new URL(baseURL!).origin)
    await page.setViewportSize({ width, height })
    await page.goto('/companies/NKE?period=quarterly')

    await search(page, 'total debt')
    await page.keyboard.press('Escape')
    await expect(page.getByRole('dialog')).toHaveCount(0)
    await expect(page.getByRole('button', { name: 'Search companies and figures' })).toBeFocused()

    const dialog = await search(page, 'total debt')
    await expect(dialog.getByRole('button', { name: /Total debt/ })).toHaveText([
      /Cash & debt · Debt and cash/,
      /Statements · Balance sheet/,
    ])
    await page.keyboard.press('Enter')
    await expect(page.locator('#panel-2')).toBeFocused()
    await expect(page).toHaveURL(/\/companies\/NKE\?period=quarterly#cash-debt$/)

    await search(page, 'eps')
    await page.keyboard.press('Enter')
    await expectClearOfTheBar(page, /Diluted earnings per share/)
    await expect(page).toHaveURL(/#panel-3$/)
    const trigger = page.getByRole('button', { name: EPS, exact: true })
    await trigger.press('Enter')
    const plot = page.getByRole('dialog', { name: EPS }).getByRole('slider')
    await expect(plot).toHaveAttribute('aria-valuetext', /FY2026.*2 USD millions/)
    await expect(plot.locator('[data-mark="bar"]')).toHaveCount(2)
    await expect(page.getByRole('dialog').getByText(/fiscal year end moved/)).toHaveCount(0)
    await plot.press('Home')
    await expect(plot).toHaveAttribute('aria-valuetext', /FY2025.*1 USD millions/)
    await page.keyboard.press('Escape')
    await page.keyboard.press('Escape')
    await expect(trigger).toBeFocused()
    await page.getByRole('button', { name: 'Income statement actions' }).click()
    await expect(page.getByRole('radio', { name: 'All data' })).toBeChecked()
    await page.keyboard.press('Escape')

    const again = await search(page, 'total debt')
    await again.getByRole('button', { name: /Balance sheet/ }).press('Enter')
    await expectClearOfTheBar(page, /Total debt/)
    await expect(page.locator('tr[data-found]')).toHaveCount(1)
    await page.locator('#panel-4').getByRole('button', { name: 'Data gaps' }).click()
    await expect(page.getByText(/Total debt: not found in FY2026/)).toBeVisible()
    expect(await sidewaysScroll(page)).toBeLessThanOrEqual(0)

    expect(elsewhere, 'requests to another origin').toEqual([])
    expect(unmocked, 'api calls without a mock').toEqual([])
  })
}

test('opens a statement row from Questions without saving a change of level', async ({ page, baseURL }) => {
  const { elsewhere, unmocked } = await open(page, new URL(baseURL!).origin)
  let release!: () => void
  const lines = new Promise<void>((resolve) => (release = resolve))
  await page.route('**/layout/lines*', async (route) => {
    await lines
    await route.fallback()
  })
  await page.goto('/companies/NKE/questions')
  await search(page, 'eps')
  await page.keyboard.press('Enter')
  release()
  await expect(page).toHaveURL(/companies\/NKE#panel-3$/)
  await expectClearOfTheBar(page, /Diluted earnings per share/)
  expect(elsewhere).toEqual([])
  expect(unmocked).toEqual([])
})

test('search offers both figures and companies and loads only the selected new ticker', async ({ page, baseURL }) => {
  await open(page, new URL(baseURL!).origin)
  const loads: string[] = []
  await page.route('**/companies/search*', (route) => route.fulfill({ json: [
    { ticker: 'DEBT', name: 'Debt Services', loaded: false },
    { ticker: 'DTS', name: 'Debt Systems', loaded: true },
  ] }))
  await page.route('**/companies/DEBT/load', (route) => {
    loads.push(route.request().method())
    return route.fulfill({ json: { id: 21, status: 'queued' } })
  })
  await page.route('**/jobs/21', (route) => route.fulfill({ json: { id: 21, status: 'done' } }))
  await page.route('**/companies/DEBT**', (route) => {
    if (route.request().method() === 'POST') return route.fallback()
    return route.fallback({ url: route.request().url().replace('/DEBT', '/NKE') })
  })
  await page.goto('/companies/NKE')
  const dialog = await search(page, 'debt')
  await expect(dialog.getByText('Figures in NKE')).toBeVisible()
  await expect(dialog.getByText('Debt Systems')).toBeVisible()
  expect(loads).toEqual([])
  await dialog.getByRole('button', { name: /Debt Services/ }).click()
  await expect(page).toHaveURL(/companies\/DEBT$/)
  expect(loads).toEqual(['POST'])
})
