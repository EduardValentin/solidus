import { expect, test, type Locator, type Page, type Route } from '@playwright/test'

import type { components } from '../src/api/schema'
import { NO_QUESTIONS, NO_RESEARCH, NO_UPDATE } from './support.ts'

type Schemas = components['schemas']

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
}

const gaps = (closed: boolean) => ({
  evidence: closed ? [{
    label: 'Operating income', fiscal_year: 2026, outcome: 'reported', value: 12000000,
    accession: 'sample-annual-report', passage: 'Operating income was $12 million for the year.',
    scale_passage: null,
  }] : [],
  groups: [
    ...(closed
      ? []
      : [{ sentence: '1 line item has no source', entries: [{ label: 'Operating income', fiscal_years: [2026] }] }]),
    {
      sentence: '1 revenue breakdown is missing',
      entries: [{ label: 'No revenue breakdown by sales channel', fiscal_years: [] }],
    },
  ],
})

const run = (finished: boolean): Schemas['Run'] => ({
  id: 7,
  kind: 'close_gaps',
  company: 'NKE',
  request: {},
  status: finished ? 'completed' : 'running',
  status_label: finished ? 'done' : 'working',
  error: null,
  result: finished ? 'Closed operating income. Still open: channels.' : null,
  conversation: null,
  budget_usd: 3,
  estimated_usd: finished ? 0.42 : 0,
  estimate_note: 'Estimated at API list prices.',
  usage: [],
  steps: [
    {
      key: 'collect:NKE',
      label: 'Collect NKE',
      agent: 'data-collector',
      status: finished ? 'done' : 'running',
      outcome: null,
      error: null,
      findings: [],
      usage: [],
      estimated_usd: 0,
      attempts: 1,
      started_at: '2026-12-25T12:00:01Z',
      finished_at: null,
    },
  ],
  cancel_requested: false,
  created_at: '2026-12-25T12:00:00Z',
  started_at: '2026-12-25T12:00:01Z',
  finished_at: finished ? '2026-12-25T12:01:00Z' : null,
  last_event: finished ? 6 : 3,
})

const event = (seq: number, kind: string, payload: object = {}) =>
  `event: ${kind}\nid: ${seq}\ndata: ${JSON.stringify({ run_id: 7, seq, at: '2026-12-25T12:00:02Z', step: 'collect:NKE', kind, payload })}\n\n`

const READING = event(3, 'text', { text: 'Reading the income statement.' })

const FIRST_EVENTS = ['retry: 50\n\n', event(1, 'run_started'), event(2, 'step_started'), READING].join('')

// Sends event 3 again, which the page must not list twice.
const LAST_EVENTS = [
  READING,
  event(4, 'tool_call', { tool: 'resolve_gap' }),
  event(5, 'step_finished'),
  event(6, 'run_finished'),
].join('')

const END = 'event: end\ndata: {}\n\n'

/** The api and the stream. The stream breaks off after three events; `finish` lets the next connection go on. */
async function answerFromTheMocks(page: Page, origin: string) {
  const elsewhere: string[] = []
  const unmocked: string[] = []
  const streams: string[] = []
  let finish = () => {}
  const released = new Promise<void>((resolve) => (finish = resolve))
  let started = false
  let finished = false

  const listed = (runs: Schemas['Run'][]) => ({ runs, more: 0 })
  const mocks: Record<string, () => unknown> = {
    'GET /api/companies': () => [COMPANY],
    'GET /api/companies/NKE': () => ({ ...COMPANY, gaps: gaps(finished), waiting: [], year_end_changes: [] }),
    'GET /api/companies/NKE/research': () => NO_RESEARCH,
    'GET /api/companies/NKE/quarter-update': () => NO_UPDATE,
    'GET /api/companies/NKE/notebook': () => ({ edits: [] }),
    'GET /api/companies/NKE/thread': () => NO_QUESTIONS,
    'GET /api/companies/NKE/layout': () => ({
      company: 'NKE',
      template: { id: 1, name: 'Standard', is_default: true },
      grid: { columns: 12 },
      latest_periods: { FY: { label: 'FY2026', period_end: '2026-05-31' }, Q: null },
      tabs: [{ key: 'overview', label: 'Overview' }],
      panels: [],
      hidden: [],
      defaults: [],
      more: 0,
    }),
    'GET /api/tables/price_history': () => ({ rows: [] }),
    'GET /api/tables/peer_links': () => ({ rows: [] }),
    'GET /api/run-kinds': () => ({ kinds: [{ kind: 'close_gaps', default_budget_usd: 3 }], budget_limit_usd: 50 }),
    'GET /api/runs?active=true&limit=100': () => listed(started && !finished ? [run(false)] : []),
    'GET /api/runs?company=NKE&kind=close_gaps&limit=1': () => listed(finished ? [run(true)] : []),
    'GET /api/runs?limit=20&offset=0': () => listed([run(finished)]),
    'GET /api/runs/7': () => run(finished),
    'POST /api/runs': () => {
      started = true
      return run(false)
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
    if (url.pathname === '/api/runs/7/events/stream') {
      const stream = (body: string) => route.fulfill({ contentType: 'text/event-stream', body })
      streams.push(url.search)
      if (streams.length === 1) return stream(FIRST_EVENTS)
      await released
      if (finished) return stream(END)
      finished = true
      return stream(LAST_EVENTS + END)
    }
    const asked = `${request.method()} ${url.pathname}${url.search}`
    const mock = mocks[asked] ?? mocks[`${request.method()} ${url.pathname}`]
    if (!mock) {
      unmocked.push(asked)
      return route.abort()
    }
    return route.fulfill({ json: mock() })
  })

  return { elsewhere, unmocked, streams, finish: () => finish() }
}

async function tabTo(page: Page, target: Locator, key = 'Tab') {
  await expect(target).toBeVisible()
  for (let presses = 0; presses < 30; presses++) {
    await page.keyboard.press(key)
    if (await target.evaluate((element) => element === document.activeElement)) return
  }
  throw new Error(`${key} never reached ${target}`)
}

const overflow = (page: Page) =>
  page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)

test('start closing gaps, see a step work and end, see the count of gaps fall', async ({ page, baseURL }) => {
  const { elsewhere, unmocked, streams, finish } = await answerFromTheMocks(page, new URL(baseURL!).origin)
  await page.setViewportSize({ width: 390, height: 844 })

  await page.goto('/companies/NKE')
  await expect(page.getByRole('heading', { level: 1, name: 'NKE' })).toBeFocused()
  await tabTo(page, page.getByRole('button', { name: '2 data gaps' }))
  await page.keyboard.press('Enter')
  const gapList = page.getByRole('dialog', { name: /data gap/ })
  await expect(gapList.getByText('1 line item has no source')).toBeVisible()
  await expect(gapList.getByText('Operating income (FY2026)')).toBeVisible()

  await tabTo(page, page.getByRole('dialog').locator('footer').getByRole('button', { name: 'Close gaps' }))
  await page.keyboard.press('Enter')
  const dialog = page.getByRole('dialog', { name: 'Close gaps' })
  await expect(dialog.getByRole('spinbutton', { name: 'Budget, in estimated dollars' })).toHaveValue('3')
  await tabTo(page, dialog.getByRole('button', { name: 'Start' }))
  await page.keyboard.press('Enter')

  await expect(page).toHaveURL(/\/companies\/NKE\?run=7$/)
  await expect(dialog).toHaveCount(0)
  await expect(gapList).toHaveCount(0)
  const view = page.getByRole('region', { name: 'NKE · Close gaps' })
  await expect(view.getByRole('heading', { level: 2 })).toBeFocused()
  await expect(view.getByRole('log', { name: 'Events of Collect NKE' })).toContainText('Reading the income statement.')
  await expect(view.getByText('Running')).toBeVisible()
  const closeAssistant = page.getByRole('button', { name: 'Close assistant' })
  await closeAssistant.click()
  const marked = page.getByRole('button', { name: 'Menu, Run in progress' })
  await expect(marked).toBeVisible()
  await marked.click()
  await expect(page.getByRole('link', { name: 'Runs, 1 waiting or working' })).toBeVisible()
  await page.keyboard.press('Escape')
  expect(await overflow(page), 'sideways scroll while the run works').toBeLessThanOrEqual(0)

  const activity = page.getByRole('button', { name: /Close gaps ·/ })
  await activity.click()
  finish()

  await expect(view.getByText('Closed operating income. Still open: channels.')).toBeVisible()
  await expect(view.getByRole('button', { name: 'Stop run' })).toBeHidden()
  await closeAssistant.click()
  await expect(marked).toBeHidden()
  await page.getByRole('button', { name: '1 data gap' }).click()
  await expect(gapList.getByText('1 revenue breakdown is missing')).toBeVisible()
  await expect(gapList.getByText('Operating income (FY2026)')).toHaveCount(0)
  const citations = gapList.getByText('Annual report citations (1)')
  await citations.click()
  await expect(gapList.getByText('Reported $12,000,000')).toBeVisible()
  await expect(gapList.getByText('Operating income was $12 million for the year.')).toBeVisible()
  await expect(gapList.getByText('Form 10-K · sample-annual-report')).toBeVisible()
  expect(await overflow(page)).toBeLessThanOrEqual(0)
  await citations.click()
  await expect(gapList).toContainText('Last attempt · 25 Dec 2026 · done')
  await page.keyboard.press('Escape')
  await expect(page.getByRole('button', { name: '1 data gap' })).toBeFocused()
  // The browser connects again by itself to the same address. Interception hides its Last-Event-ID header.
  expect(streams.slice(0, 2), 'the broken stream is taken up').toEqual(['?after=0', '?after=0'])
  await activity.click()
  await view.locator('summary', { hasText: 'Collect NKE' }).click()
  const events = view.getByRole('log', { name: 'Events of Collect NKE' }).getByRole('listitem')
  await expect(events).toHaveCount(2)
  await expect(events).toContainText(['Reading the income statement.', 'Resolve gap'])

  await closeAssistant.click()
  await tabTo(page, page.getByRole('button', { name: 'Menu' }), 'Shift+Tab')
  await page.keyboard.press('Enter')
  await tabTo(page, page.getByRole('navigation', { name: 'Main' }).getByRole('link', { name: 'Runs' }))
  await page.keyboard.press('Enter')
  await expect(page.getByRole('heading', { level: 1, name: 'Runs' })).toBeFocused()
  await tabTo(page, page.getByRole('table', { name: 'Newest first' }).getByRole('link', { name: 'NKE' }))
  await page.keyboard.press('Enter')
  await expect(page).toHaveURL(/\/runs\?run=7$/)
  await expect(page.getByRole('heading', { level: 1, name: 'NKE · Close gaps' })).toBeFocused()
  await expect(page.getByText('Closed operating income. Still open: channels.')).toBeVisible()
  expect(await overflow(page), 'sideways scroll on the Runs page').toBeLessThanOrEqual(0)

  expect(elsewhere, 'requests to another origin').toEqual([])
  expect(unmocked, 'api calls without a mock').toEqual([])
})
