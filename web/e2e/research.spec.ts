import { expect, test, type Page } from '@playwright/test'

import type { components } from '../src/api/schema'
import { answerFromTheMocks, LOADED, NO_QUESTIONS, NO_UPDATE, run, sidewaysScroll, tabTo } from './support.ts'

type Schemas = components['schemas']

const PANEL: Schemas['PanelAnswer'] = {
  id: 1,
  key: 'revenue',
  type: 'figure',
  title: 'Revenue',
  level: 'trend',
  tab: 'overview',
  basis: 'annual',
  sizes: { glance: { w: 3 }, trend: { w: 6 }, all_data: { w: 12 } },
  series: [],
  stacked: false,
  table: null,
  argument: null,
  origin: 'template',
  hidden: false,
  broken: null,
}

const DATA: Schemas['PanelDataAnswer'] = {
  panel_id: 1,
  company: 'NKE',
  type: 'figure',
  title: 'Revenue',
  period_type: 'FY',
  follows_period_switch: false,
  periods: [],
  more_periods: 0,
  series: [],
  headline: null,
  members: null,
  table: null,
  gap: null,
  unavailable: null,
}

const REASON = 'Sales have held their level for five years.'

const item = (changes: Partial<Schemas['ResearchItem']>): Schemas['ResearchItem'] => ({
  item: 'section:business',
  kind: 'section',
  title: 'Business',
  state: 'passed',
  level: null,
  shown_with: null,
  renewed_by: 'annual_report',
  needs_renewal: false,
  rests_on: 'FY2026',
  findings_count: 0,
  words: 9,
  saved_at: '2026-12-26T12:00:00Z',
  run_id: 5,
  text: 'NIKE sells footwear. [annual report 2025, business]',
  sources: [],
  findings: [],
  fields: {},
  ...changes,
})

const judgment = (target: string, title: string, level: 'watch' | 'fine') =>
  item({ item: `judgment:${target}`, kind: 'judgment', title, level, text: REASON })

const WRITTEN = [item({}), judgment('statement:balance_sheet', 'Balance sheet', 'watch')]

const COMPANY: Schemas['CompanyEntry'] = {
  ticker: 'NKE',
  name: 'NIKE, Inc.',
  favourite: false,
  ...LOADED,
  depth: 'researched',
  refreshed_at: null,
  warning: null,
  jobs: [],
  attention: [],
  revenue: null,
}

/** NKE with one panel; a judgment of it appears once the run the owner starts has ended. */
async function openNike(page: Page, baseURL: string) {
  let started = false
  let reads = 0
  const judged = () => started && reads > 1
  const queued = () => ({ ...run(9, judged() ? 'completed' : 'running'), kind: 'judgment' })
  const asked = await answerFromTheMocks(page, new URL(baseURL).origin, {
    'GET /api/companies': () => [COMPANY],
    'GET /api/companies/NKE': () => ({ ...COMPANY, gaps: { groups: [] }, waiting: [], year_end_changes: [] }),
    'GET /api/companies/NKE/quarter-update': () => NO_UPDATE,
    'GET /api/companies/NKE/thread': () => NO_QUESTIONS,
    'GET /api/companies/NKE/documents': () => ({
      documents: ['business', 'risk_factors'].map((name) => ({ path: `NKE/annual-report-2025/${name}.md` })),
      more: 0,
    }),
    'GET /api/companies/NKE/documents/view': () => ({
      html: '<div style="height:1500px"></div><h2 id="section-business">Business</h2>' +
        '<div style="height:1500px"></div><h2 id="section-risk_factors">Risk factors</h2><div style="height:1500px"></div>',
      fiscal_year: 2025,
      url: 'https://example.org/report.htm',
    }),
    'GET /api/companies/NKE/statements/income/2025/as-filed': () => ({
      rows: [{ position: 1, depth: 0, label: 'Net income', is_total: true, presented_value: 1250000, unit: 'USD' }],
    }),
    'GET /api/companies/NKE/research': () => ({
      latest: null,
      items: judged() ? [...WRITTEN, judgment('panel:1', '1', 'fine')] : WRITTEN,
      more: 0,
    }),
    'GET /api/companies/NKE/layout': () => ({
      company: 'NKE',
      template: { id: 1, name: 'Standard', is_default: true },
      grid: { columns: 12 },
      latest_periods: { FY: { label: 'FY2026', period_end: '2026-05-31' }, Q: null },
      tabs: [{ key: 'overview', label: 'Overview' }],
      panels: [PANEL],
      hidden: [],
      defaults: [],
      more: 0,
    }),
    'GET /api/companies/NKE/panels/1/data': () => DATA,
    'GET /api/tables/peer_links': () => ({ rows: [] }),
    'GET /api/run-kinds': () => ({ kinds: [{ kind: 'judgment', default_budget_usd: 2 }], budget_limit_usd: 50 }),
    'GET /api/runs': () => ({ runs: started && !judged() ? [queued()] : [], more: 0 }),
    'GET /api/runs/9': () => {
      reads++
      return queued()
    },
    'GET /api/runs/9/events': () => ({ events: [], more: 0 }),
    'POST /api/runs': () => {
      started = true
      return queued()
    },
  })
  // The stream ends at once, so the page reads the run again and finds it done.
  await page.route('**/api/runs/9/events/stream*', (route) =>
    route.fulfill({ contentType: 'text/event-stream', body: 'event: end\ndata: {}\n\n' }),
  )
  await page.goto('/companies/NKE')
  return asked
}

test('judge a panel, see its marker appear and open its reason on the research page', async ({ page, baseURL }) => {
  const { elsewhere, unmocked } = await openNike(page, baseURL!)
  const panel = page.locator('#panel-1')
  const marker = panel.getByRole('button', { name: 'Fine judgment of Revenue', exact: true })
  await expect(page.getByRole('heading', { level: 1, name: 'NKE' })).toBeFocused()
  await expect(marker).toHaveCount(0)

  await tabTo(page, panel.getByRole('button', { name: 'Revenue actions' }))
  await page.keyboard.press('Enter')
  await tabTo(page, page.getByRole('dialog').getByRole('button', { name: 'Judge this' }))
  await page.keyboard.press('Enter')
  await expect(page.getByRole('spinbutton')).toHaveValue('2')
  await tabTo(page, page.getByRole('button', { name: 'Start' }))
  await page.keyboard.press('Enter')

  await expect(marker).toBeVisible({ timeout: 15_000 })
  await expect(page.getByText('New research: Revenue.')).toHaveAttribute('role', 'status')

  const navigation = page.getByRole('navigation', { name: 'Company' })
  await navigation.getByRole('link', { name: 'Research' }).focus()
  await page.keyboard.press('Enter')
  await expect(page.getByRole('heading', { level: 1, name: 'NKE' })).toBeFocused()
  await tabTo(page, page.getByRole('link', { name: 'Judgments' }), 40)
  await page.keyboard.press('Enter')

  const reason = page.locator('#judgment-panel-1')
  await tabTo(page, reason.locator('summary'), 40)
  await page.keyboard.press('Enter')
  await expect(reason.getByText(REASON)).toBeVisible()

  expect(elsewhere, 'requests to another origin').toEqual([])
  expect(unmocked, 'api calls without a mock').toEqual([])
})

for (const width of [390, 1440]) {
  test(`the overview leads to a judgment and does not scroll sideways at ${width} pixels`, async ({
    page,
    baseURL,
  }) => {
    await page.setViewportSize({ width, height: 844 })
    const { unmocked } = await openNike(page, baseURL!)
    const row = page.getByRole('list', { name: 'Financial judgments' }).getByRole('listitem').filter({ hasText: 'Balance sheet' })
    const listed = row.getByRole('link', { name: 'Balance sheet' })
    await expect(row).toContainText('Watch')
    await expect(page.getByRole('textbox', { name: /Ask a new question/ })).toBeVisible()
    expect(await sidewaysScroll(page)).toBe(0)

    await listed.focus()
    await page.keyboard.press('Enter')

    await expect(page).toHaveURL(/\/companies\/NKE\/research#judgment-statement-balance_sheet$/)
    await expect(page.locator('#judgment-statement-balance_sheet')).toHaveAttribute('open', '')
    await expect(page.locator('#judgment-statement-balance_sheet summary')).toBeFocused()
    expect(await sidewaysScroll(page)).toBe(0)
    expect(unmocked, 'api calls without a mock').toEqual([])
  })
}

test('open a cited filing at its section and read the filed figures on a phone', async ({ page, baseURL }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  const { unmocked } = await openNike(page, baseURL!)
  await page.goto('/companies/NKE/research#section-business')
  const citation = page.getByRole('button', { name: 'annual report 2025, business' })
  await citation.click()
  const dialog = page.getByRole('dialog')
  const frame = dialog.frameLocator('iframe')
  await expect(dialog).toHaveCSS('height', '844px')
  await expect(dialog.locator('iframe')).toHaveAttribute('sandbox', '')
  await expect(frame.getByText('Business')).toBeInViewport()

  const contents = dialog.getByRole('combobox', { name: 'Contents' })
  await contents.selectOption({ label: 'Risk factors 2025' })
  await expect(frame.getByText('Risk factors')).toBeInViewport()
  await contents.selectOption({ label: 'Income statement' })
  await expect(dialog.getByRole('row', { name: 'Net income $1,250,000' })).toBeVisible()
  expect(await sidewaysScroll(page)).toBe(0)
  await dialog.getByRole('button', { name: 'Close' }).click()
  await expect(citation).toBeFocused()
  expect(unmocked).toEqual([])
})

test('a PDF fills the viewer and keeps the original file available', async ({ page, baseURL }) => {
  await page.setContent('<h1>Annual report</h1>')
  const pdf = await page.pdf()
  await openNike(page, baseURL!)
  await page.route('**/documents/view?*', (route) => route.fulfill({
    contentType: 'application/pdf',
    headers: { 'X-Document-URL': encodeURIComponent('https://example.org/report.pdf') },
    body: pdf,
  }))
  await page.goto('/companies/NKE/research#section-business')
  await page.getByRole('button', { name: 'annual report 2025, business' }).click()

  const dialog = page.getByRole('dialog')
  const frame = dialog.getByTitle('PDF document')
  await expect(frame).toHaveAttribute('src', /^blob:/)
  await expect(dialog.getByRole('link', { name: 'Original' })).toHaveAttribute('href', 'https://example.org/report.pdf')
  expect((await frame.boundingBox())!.height).toBeGreaterThan(page.viewportSize()!.height * 0.75)
})
