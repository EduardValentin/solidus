import { expect, test, type Page } from '@playwright/test'

import type { components } from '../src/api/schema'
import { answerFromTheMocks, LOADED, NO_QUESTIONS, NO_UPDATE, run, sidewaysScroll, tabTo } from './support.ts'

type Schemas = components['schemas']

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

const SHEET = 'statement:balance_sheet'
const GUIDANCE = 'statement:guidance_against_results'

const item = (name: string, title: string, renewed: boolean): Schemas['ResearchItem'] => ({
  item: name,
  kind: name.startsWith('judgment:') ? 'judgment' : 'section',
  title,
  state: 'passed',
  level: name.startsWith('judgment:') ? 'fine' : null,
  shown_with: null,
  renewed_by: 'quarter',
  needs_renewal: !renewed,
  rests_on: renewed ? 'FY2027 Q1' : 'FY2026 Q4',
  findings_count: 0,
  words: 5,
  saved_at: '2026-12-26T12:00:00Z',
  run_id: 5,
  text: 'Orders grew in every region.',
  sources: [],
  findings: [],
  fields: {},
})

const renewal = (target: string, title: string) => ({ target, title, rests_on: 'FY2026 Q4', selected: true })

const OFFERED: Schemas['QuarterUpdatePreview'] = {
  ...NO_UPDATE,
  offered: true,
  reason: null,
  sections: [
    { key: 'calls/FY2027Q1', title: 'Earnings call FY2027 Q1', why: 'new', rests_on: null, selected: true },
    { key: 'call_trends', title: 'Earnings trends', why: 'needs renewal', rests_on: 'FY2026 Q4', selected: true },
  ],
  judgments: [renewal(SHEET, 'Balance sheet'), renewal(GUIDANCE, 'Guidance against results')],
  kpis_waiting: [{ name: 'stores_opened', label: 'Stores opened' }],
  annual_report_items: 3,
  annual_report_note: '3 items wait for a research run, because they are renewed by the annual report',
}

/** NKE with a new quarter. The run renews what stays checked, and works until `finish`. */
async function openNike(page: Page, baseURL: string) {
  let status: 'none' | 'running' | 'completed' = 'none'
  let finish = () => {}
  const released = new Promise<void>((resolve) => (finish = resolve))
  const done = () => status === 'completed'
  const update = (): Schemas['Run'] => ({
    ...run(9, done() ? 'completed' : 'running'),
    kind: 'quarter_update',
    budget_usd: 5,
    result: done() ? `still needing renewal: ${SHEET}` : null,
  })
  const asked = await answerFromTheMocks(page, new URL(baseURL).origin, {
    'GET /api/companies': () => [COMPANY],
    'GET /api/companies/NKE': () => ({ ...COMPANY, gaps: { groups: [] }, waiting: [], year_end_changes: [] }),
    'GET /api/companies/NKE/quarter-update': () =>
      done() ? { ...OFFERED, sections: [], judgments: [renewal(SHEET, 'Balance sheet')], kpis_waiting: [] } : OFFERED,
    'GET /api/companies/NKE/thread': () => NO_QUESTIONS,
    'GET /api/companies/NKE/research': () => ({
      latest: null,
      items: [
        item('section:call_trends', 'Earnings trends', done()),
        item(`judgment:${SHEET}`, 'Balance sheet', false),
        item(`judgment:${GUIDANCE}`, 'Guidance against results', done()),
      ],
      more: 0,
    }),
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
    'GET /api/tables/peer_links': () => ({ rows: [] }),
    'GET /api/run-kinds': () => ({ kinds: [{ kind: 'quarter_update', default_budget_usd: 5 }], budget_limit_usd: 50 }),
    'GET /api/runs': () => ({ runs: status === 'running' ? [update()] : [], more: 0 }),
    'GET /api/runs/9': update,
    'POST /api/runs': () => {
      status = 'running'
      return update()
    },
  })
  await page.route('**/api/runs/9/events/stream*', async (route) => {
    await released
    status = 'completed'
    return route.fulfill({ contentType: 'text/event-stream', body: 'event: end\ndata: {}\n\n' })
  })
  await page.goto('/companies/NKE')
  return { ...asked, finish: () => finish() }
}

test('updates a company for a new quarter', async ({ page, baseURL }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  const { elsewhere, unmocked, finish } = await openNike(page, baseURL!)
  const offer = page.getByRole('button', { name: 'Update for FY2027Q1' })
  const form = page.getByRole('form', { name: 'Update for FY2027Q1' })
  const marks = page.getByRole('main').getByText('Needs renewal')
  await expect(page.getByRole('heading', { level: 1, name: 'NKE' })).toBeFocused()
  await expect(marks).toHaveCount(3)

  await tabTo(page, offer)
  await page.keyboard.press('Enter')
  await expect(form.getByRole('heading', { level: 2 })).toBeFocused()
  await expect(form.getByRole('checkbox', { checked: true })).toHaveCount(5)
  await expect(form.getByText('Budget: $5.00, estimated')).toBeVisible()
  await expect(form.getByText(/3 items wait for a research run/)).toBeVisible()
  expect(await sidewaysScroll(page), 'sideways scroll with the checklist open').toBeLessThanOrEqual(0)

  await tabTo(page, form.getByRole('checkbox', { name: 'Balance sheet' }))
  await page.keyboard.press('Space')
  const start = form.getByRole('button', { name: 'Start the update' })
  await tabTo(page, start)
  await page.keyboard.press('Enter')
  const dialog = page.getByRole('dialog', { name: 'Update for FY2027Q1' })
  await expect(dialog.getByRole('spinbutton')).toHaveValue('5')
  await page.keyboard.press('Escape')
  await expect(start).toBeFocused()
  await page.keyboard.press('Enter')
  await tabTo(page, dialog.getByRole('button', { name: 'Start' }))
  const posted = page.waitForRequest((request) => request.method() === 'POST')
  await page.keyboard.press('Enter')

  expect((await posted).postDataJSON()).toEqual({
    kind: 'quarter_update',
    company: 'NKE',
    request: { sections: ['calls/FY2027Q1', 'call_trends'], judgments: [GUIDANCE], kpis: true },
    budget_usd: 5,
  })
  const view = page.getByRole('region', { name: 'NKE · Quarter update' })
  await expect(view.getByRole('heading', { level: 2 })).toBeFocused()
  await expect(form).toHaveCount(0)
  await expect(offer).toHaveCount(0)
  expect(await sidewaysScroll(page), 'sideways scroll while the run works').toBeLessThanOrEqual(0)

  finish()

  await expect(view.getByText(`still needing renewal: ${SHEET}`)).toBeVisible()
  await page.getByRole('button', { name: 'Close assistant' }).click()
  await expect(marks).toHaveCount(1)
  await offer.click()
  await expect(form.getByRole('checkbox')).toHaveCount(1)
  await expect(form.getByRole('checkbox', { name: 'Balance sheet' })).toBeChecked()
  await tabTo(page, form.getByRole('button', { name: 'Cancel' }))
  await page.keyboard.press('Enter')
  await expect(form).toHaveCount(0)
  await expect(offer).toBeFocused()

  expect(elsewhere, 'requests to another origin').toEqual([])
  expect(unmocked, 'api calls without a mock').toEqual([])
})
