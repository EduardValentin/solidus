import { expect, test } from '@playwright/test'

import type { components } from '../src/api/schema'
import { answerFromTheMocks, NO_PROJECTIONS, NO_RESEARCH, NO_UPDATE, run } from './support.ts'

type Schemas = components['schemas']
type Reply = Schemas['ThreadMessage']['reply']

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

const ASKED = 'Add a chart of the gross margin'
const ANSWER = 'I added the panel Gross margin at the end of the page.'

const panel = (id: number, title: string): Schemas['PanelAnswer'] => ({
  id,
  key: title.toLowerCase().replaceAll(' ', '_'),
  type: 'line',
  title,
  level: 'trend',
  tab: 'overview',
  basis: 'switches',
  sizes: { glance: { w: 3 }, trend: { w: 6 }, all_data: { w: 12 } },
  series: [],
  stacked: false,
  table: null,
  argument: null,
  origin: id === 1 ? 'template' : 'company',
  hidden: false,
  broken: null,
})

const data = (id: number, title: string): Schemas['PanelDataAnswer'] => ({
  panel_id: id,
  company: 'NKE',
  type: 'line',
  title,
  period_type: 'FY',
  follows_period_switch: true,
  periods: [
    { fiscal_year: 2026, fiscal_quarter: null, period_end: '2026-05-31', label: 'FY2026', after_transition: null },
  ],
  more_periods: 0,
  series: [
    {
      key: 'gross_margin',
      label: title,
      unit: 'percent',
      axis: null,
      role: null,
      figure: null,
      missing: null,
      points: [{ value: 42.7, status: 'computed', text: '42.7' }],
    },
  ],
  headline: null,
  members: null,
  table: null,
  gap: null,
  unavailable: null,
})

test('asks for a panel and sees it on the company page', async ({ page, baseURL }) => {
  let state: Reply['state'] | null = null
  let runReads = 0

  const reply = (): Reply => ({
    run_id: 103,
    state: state!,
    text: state === 'done' ? ANSWER : null,
    error: null,
    started_runs: [],
  })
  const message = (): Schemas['ThreadMessage'] => ({
    id: 3,
    text: ASKED,
    sent_at: '2026-12-26T12:00:00+00:00',
    reply: reply(),
  })

  const thread = (): Schemas['Thread'] => {
    if (state === null) return { company: 'NKE', working: null, groups: [], more: 0 }
    const shown: Schemas['Thread'] = {
      company: 'NKE',
      working: state === 'working' ? { question_id: 3, message_id: 3, run_id: 103 } : null,
      groups: [
        {
          question_id: 3,
          question: ASKED,
          last_activity: '2026-12-26T12:00:00+00:00',
          follow_ups: 0,
          state,
          can_follow_up: state === 'done',
          messages: [message()],
        },
      ],
      more: 0,
    }
    // The reply ends after the page has been told once that it is being written.
    state = 'done'
    return shown
  }

  const added = () => (state === 'done' ? [panel(2, 'Gross margin')] : [])
  const layout = (): Schemas['LayoutAnswer'] => ({
    company: 'NKE',
    template: { id: 1, name: 'Standard', is_default: true },
    grid: { columns: 12 },
    latest_periods: { FY: { label: 'FY2026', period_end: '2026-05-31' }, Q: null },
    tabs: [{ key: 'overview', label: 'Overview' }],
    panels: [panel(1, 'Revenue'), ...added()],
    hidden: [],
    defaults: [],
    more: 0,
  })

  const { elsewhere, unmocked } = await answerFromTheMocks(page, new URL(baseURL!).origin, {
    'GET /api/companies': () => [NIKE],
    'GET /api/projections': () => NO_PROJECTIONS,
    'GET /api/runs': () => ({ runs: [], more: 0 }),
    'GET /api/runs/103': () => run(103, runReads++ === 0 ? 'running' : 'completed'),
    'GET /api/companies/NKE': () => ({ ...NIKE, gaps: { groups: [] }, waiting: [], year_end_changes: [] }),
    'GET /api/companies/NKE/research': () => NO_RESEARCH,
    'GET /api/companies/NKE/layout': layout,
    'GET /api/companies/NKE/panels/1/data': () => data(1, 'Revenue'),
    'GET /api/companies/NKE/panels/2/data': () => data(2, 'Gross margin'),
    'GET /api/tables/peer_links': () => ({ rows: [] }),
    'GET /api/companies/NKE/quarter-update': () => NO_UPDATE,
    'GET /api/companies/NKE/thread': thread,
    'POST /api/companies/NKE/thread': (): Schemas['SentMessage'] => {
      state = 'working'
      return { message: message(), question_id: 3, run_id: 103 }
    },
  })
  const main = page.getByRole('navigation', { name: 'Company' })
  const newPanel = page.getByRole('region', { name: 'Gross margin', exact: true })

  await page.goto('/companies/NKE')
  await expect(page.getByRole('region', { name: 'Revenue', exact: true })).toBeVisible()
  await expect(newPanel).toHaveCount(0)
  await page.evaluate(() => Object.assign(window, { sameDocument: true }))

  await page.getByRole('textbox', { name: 'Ask a new question about NIKE, Inc.' }).fill(ASKED)
  await page.getByRole('button', { name: 'Send', exact: true }).click()
  await expect(page).toHaveURL(/\/companies\/NKE\/questions#question-3$/)
  await expect(page.getByText(ANSWER)).toBeVisible()

  await main.getByRole('link', { name: 'Overview' }).click()
  await expect(newPanel).toBeVisible()
  expect(await page.evaluate(() => 'sameDocument' in window), 'the document was not reloaded').toBe(true)

  expect(elsewhere, 'requests to another origin').toEqual([])
  expect(unmocked, 'api calls without a mock').toEqual([])
})
