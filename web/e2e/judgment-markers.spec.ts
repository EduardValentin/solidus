import { expect, test, type Page } from '@playwright/test'

import type { components } from '../src/api/schema'
import { LOADED, NO_QUESTIONS, NO_UPDATE, answerFromTheMocks, run, sidewaysScroll, tabTo } from './support.ts'

type Schemas = components['schemas']
type Panel = Schemas['PanelAnswer']

const YEARS = [2022, 2023, 2024, 2025, 2026]
const REVENUE = { source: 'line_item', name: 'revenue' }

const panel = (
  id: number,
  type: Panel['type'],
  title: string,
  level: Panel['level'],
  changes: Partial<Panel> = {},
): Panel => ({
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
  ...changes,
})

const PANELS = [
  panel(1, 'figure', 'Revenue', 'glance'),
  panel(2, 'figure', 'Net income', 'glance'),
  panel(3, 'figure', 'Free cash flow', 'glance'),
  panel(4, 'figure', 'Return on invested capital', 'glance'),
  panel(5, 'line', 'Revenue over time', 'trend'),
  panel(6, 'built_table', 'Income statement', 'trend', { table: 'income_statement', basis: 'annual' }),
]

const data = ({ id, type, title }: Panel): Schemas['PanelDataAnswer'] => ({
  panel_id: id,
  company: 'NKE',
  type,
  title,
  period_type: 'FY',
  follows_period_switch: true,
  periods: YEARS.map((year) => ({
    fiscal_year: year,
    fiscal_quarter: null,
    period_end: null,
    label: `FY${year}`,
    after_transition: null,
  })),
  more_periods: 0,
  series: [
    {
      key: 'revenue',
      label: 'Revenue',
      unit: 'USD',
      axis: null,
      role: null,
      figure: REVENUE,
      missing: null,
      points: YEARS.map((year) => ({
        value: year * 2e7,
        status: 'resolved',
        text: (year * 20).toLocaleString('en-US'),
      })),
    },
  ],
  headline: {
    label: title,
    unit: 'USD',
    period: 'FY2026',
    value: 46_400_000_000,
    last_known: null,
    previous_period: 'FY2025',
    previous: 46_300_000_000,
    change_pct: 0.2,
    history: [44e9, 49e9, 51e9, 46.3e9, 46.4e9],
  },
  members: null,
  table:
    type !== 'built_table'
      ? null
      : {
          name: 'income_statement',
          title: 'Income statement (millions of US dollars)',
          columns: ['', ...YEARS.map((year) => `FY${year}`)],
          rows: ['Revenue', 'Cost of sales'].map((name, place) => ({
            figure: place === 0 ? REVENUE : { source: 'line_item', name: 'cost_of_sales' },
            cells: [name, ...YEARS.map(String)].map((text) => ({ text, value: null, unit: null })),
          })),
          preview_rows: [0, 1],
          notes: [],
        },
  gap: null,
  unavailable: null,
})

const judgment = (
  target: string,
  title: string,
  changes: Partial<Schemas['ResearchItem']>,
): Schemas['ResearchItem'] => ({
  item: `judgment:${target}`,
  kind: 'judgment',
  title,
  state: 'passed',
  level: 'fine',
  shown_with: null,
  renewed_by: 'quarter',
  needs_renewal: false,
  rests_on: 'FY2026',
  findings_count: 0,
  words: 9,
  saved_at: '2026-12-26T12:00:00Z',
  run_id: 5,
  text: 'Sales have held their level for five years.',
  sources: [{ kind: 'figure', ref: 'line_item:revenue:FY', note: '' }],
  findings: [],
  fields: {},
  ...changes,
})

async function openNike(page: Page, baseURL: string, width: number) {
  let confirmed = false
  let started = false
  const items = () => [
    judgment('statement:income_statement', 'Income statement', { shown_with: 'income_statement', level: 'watch' }),
    judgment('line:line_item:revenue', 'line_item:revenue', {
      level: 'concern',
      needs_renewal: true,
      rests_on: 'FY2025 Q4',
    }),
    judgment('panel:1', '1', { needs_renewal: !confirmed, rests_on: confirmed ? 'FY2027 Q1' : 'FY2026 Q4' }),
  ]
  const asked = await answerFromTheMocks(page, new URL(baseURL).origin, {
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
    'GET /api/companies': () => [],
    'GET /api/companies/NKE/quarter-update': () => NO_UPDATE,
    'GET /api/companies/NKE/thread': () => NO_QUESTIONS,
    'GET /api/runs': () => ({ runs: started ? [{ ...run(9, 'queued'), kind: 'judgment' }] : [], more: 0 }),
    'GET /api/runs/9': () => ({ ...run(9, 'queued'), kind: 'judgment' }),
    'GET /api/runs/9/events': () => ({ events: [], more: 0 }),
    'GET /api/runs/9/events/stream': () => ({}),
    'POST /api/runs': () => {
      started = true
      return { ...run(9, 'queued'), kind: 'judgment' }
    },
    'GET /api/run-kinds': () => ({ kinds: [{ kind: 'judgment', default_budget_usd: 2 }], budget_limit_usd: 50 }),
    'GET /api/explanations': () => ({
      kind: 'judgment_level',
      entries: [{ key: 'fine', label: 'Fine', what: 'Nothing to act on.', why_it_matters: '', watch_out: null }],
      more: 0,
    }),
    'GET /api/companies/NKE/figures': () => [
      { address: { company: 'NKE', ...REVENUE, period_type: 'FY' }, label: 'Revenue', unit: 'USD' },
    ],
    'GET /api/companies/NKE/figures/explain': () => ({
      address: { company: 'NKE', ...REVENUE, period_type: 'FY' },
      label: 'Revenue',
      unit: 'USD',
      entry: { what: 'What it sold.', why_it_matters: 'It is where profit starts.', watch_out: null },
      formula: null,
      history: null,
      peers: [],
    }),
    'GET /api/tables/peer_links': () => ({ rows: [] }),
    'GET /api/companies/NKE/research': () => ({ latest: null, items: items(), more: 0 }),
    'POST /api/companies/NKE/judgments/confirm': () => {
      confirmed = true
      return {}
    },
    'GET /api/companies/NKE/layout': () => ({
      company: 'NKE',
      template: { id: 1, name: 'Standard', is_default: true },
      grid: { columns: 12 },
      latest_periods: { FY: { label: 'FY2026', period_end: '2026-05-31' }, Q: null },
      tabs: [{ key: 'overview', label: 'Overview' }],
      panels: PANELS,
      hidden: [],
      defaults: [],
      more: 0,
    }),
    ...Object.fromEntries(PANELS.map((each) => [`GET /api/companies/NKE/panels/${each.id}/data`, () => data(each)])),
  })
  await page.setViewportSize({ width, height: 844 })
  await page.goto('/companies/NKE')
  await expect(page.getByRole('row', { name: /^Revenue/ })).toBeVisible()
  await expect(marker(page, 'Fine', 'Revenue')).toBeVisible()
  return asked
}

const marker = (page: Page, level: string, title: string) =>
  page.getByRole('button', { name: `${level} judgment of ${title}`, exact: true })

test('a marker opens its reason by keyboard, and Escape closes only what is on top', async ({ page, baseURL }) => {
  const { unmocked } = await openNike(page, baseURL!, 1440)
  const button = marker(page, 'Fine', 'Revenue')
  const reason = page.getByRole('dialog', { name: 'Revenue', exact: true })

  await button.hover()
  await expect(reason).toBeHidden()

  await button.focus()
  await page.keyboard.press('Enter')
  await expect(reason).toContainText('Sales have held their level for five years.')

  for (const [name, dialog] of [
    ['Explain Fine', 'Fine'],
    ['Judge again', 'Judge again'],
  ]) {
    const opener = reason.getByRole('button', { name })
    await tabTo(page, opener)
    await page.keyboard.press('Enter')
    const over = page.getByRole('dialog', { name: dialog, exact: true })
    await expect(over).toBeVisible()
    await page.keyboard.press('Escape')
    await expect(over).toBeHidden()
    await expect(reason).toBeVisible()
    await expect(opener).toBeFocused()
  }

  await page.keyboard.press('Escape')
  await expect(reason).toBeHidden()
  await expect(button).toBeFocused()

  await button.click()
  await expect(reason).toBeVisible()
  await page.getByRole('heading', { name: 'NKE', exact: true }).click()
  await expect(reason).toBeVisible()
  await page.getByRole('button', { name: 'Close assistant' }).click()
  await expect(reason).toBeHidden()
  expect(unmocked, 'api calls without a mock').toEqual([])
})

test('confirming unchanged removes the mark and keeps the reason open with the focus', async ({ page, baseURL }) => {
  await openNike(page, baseURL!, 390)
  const tile = page.locator('#panel-1')
  const reason = page.getByRole('dialog', { name: 'Revenue', exact: true })
  await expect(tile.getByText('Needs renewal · rests on FY2026 Q4')).toBeVisible()

  await marker(page, 'Fine', 'Revenue').click()
  await reason.getByRole('button', { name: 'Confirm unchanged' }).click()

  await expect(reason.getByText('Rests on FY2027 Q1')).toBeVisible()
  await expect(tile.getByText(/Needs renewal/)).toHaveCount(0)
  await page.keyboard.press('Escape')
  await expect(reason).toBeHidden()
  await expect(marker(page, 'Fine', 'Revenue')).toBeFocused()
})

test('a run started from a reason closes it and takes the focus to the run', async ({ page, baseURL }) => {
  await openNike(page, baseURL!, 1440)
  await marker(page, 'Fine', 'Revenue').click()
  const reason = page.getByRole('dialog', { name: 'Revenue', exact: true })
  await reason.getByRole('button', { name: 'Judge again' }).click()
  await expect(page.getByRole('spinbutton')).toHaveValue('2')

  await page.getByRole('button', { name: 'Start' }).click()

  await expect(reason).toBeHidden()
  await expect(page.locator('h2:focus')).toBeVisible()
  await page.locator('#panel-2').getByRole('button').first().click()
  await expect(page.getByRole('dialog').getByRole('button', { name: 'Judge this' })).toHaveAccessibleDescription(
    'A run is working for this company',
  )
})

test('Escape in the dialog over an opened row leaves the row open', async ({ page, baseURL }) => {
  await openNike(page, baseURL!, 1440)
  const table = page.locator('#panel-6')
  await table.getByRole('button', { name: 'Explain Cost of sales' }).click()
  await page.getByRole('dialog', { name: 'Cost of sales' }).getByRole('button', { name: 'Judge this' }).click()
  await expect(page.getByRole('spinbutton')).toHaveValue('2')
  await page.getByRole('spinbutton').focus()

  await page.keyboard.press('Escape')

  await expect(page.getByRole('dialog', { name: 'Cost of sales' })).toBeVisible()
})

for (const width of [390, 1440]) {
  test(`the markers stay inside their panels at ${width} pixels`, async ({ page, baseURL }) => {
    await openNike(page, baseURL!, width)

    expect(await sidewaysScroll(page)).toBe(0)
    const outside = await page.locator('section[id^="panel-"]').evaluateAll((panels) =>
      panels.flatMap((panel) => {
        const { left, right } = panel.getBoundingClientRect()
        return [...panel.querySelectorAll('button[popovertarget], button:not(td button):not(th button)')]
          .map((button) => ({ text: `${panel.id} ${button.textContent}`, box: button.getBoundingClientRect() }))
          .filter(({ box }) => box.width > 0 && (box.left < left || box.right > right))
          .map(({ text }) => text)
      }),
    )
    expect(outside).toEqual([])

    const tiles = await Promise.all([1, 2, 3, 4].map(async (id) => (await page.locator(`#panel-${id}`).boundingBox())!))
    if (width === 390) {
      expect(tiles[1].y).toBe(tiles[0].y)
      expect(tiles[2].y).toBeGreaterThan(tiles[0].y)
      expect(tiles[3].y).toBe(tiles[2].y)
      await expect(page.locator('#panel-2').getByRole('button', { name: 'Judge this' })).toBeHidden()
    }

    await marker(page, 'Concern', 'Revenue').first().click()
    const reason = page.getByRole('dialog', { name: 'Revenue', exact: true })
    await expect(reason).toBeInViewport({ ratio: 1 })
  })
}
