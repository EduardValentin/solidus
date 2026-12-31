import { expect, test } from '@playwright/test'

import { group, message, thread } from '../src/features/thread/testing.ts'
import { noVerdict, projection, tracked, tracking, valuedCase, verdict } from '../src/features/projection/testing.ts'
import { answerFromTheMocks, run, sidewaysScroll, tabTo } from './support.ts'

const COMPANY = {
  'GET /api/companies/NKE': () => ({
    ticker: 'NKE',
    name: 'NIKE, Inc.',
    depth: 'researched',
    favourite: false,
    loaded_at: '2026-12-25T12:00:00Z',
    jobs: [],
    attention: [],
    gaps: { groups: [] },
    waiting: [],
    year_end_changes: [],
    proposal_refusal: null,
  }),
  'GET /api/companies/NKE/layout': () => ({ company: 'NKE', tabs: [], panels: [], hidden: [], defaults: [] }),
  'GET /api/companies/NKE/quarter-update': () => ({ offered: false }),
}

const edited = projection({
  cases: [valuedCase('bull'), { ...valuedCase('base'), yearly_return_pct: 6.2 }, valuedCase('bear')],
})

test('open a stored projection and change an assumption by keyboard', async ({ page, baseURL }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  let stored = projection()
  const { elsewhere, unmocked } = await answerFromTheMocks(page, new URL(baseURL!).origin, {
    ...COMPANY,
    'GET /api/runs': () => ({ runs: [], more: 0 }),
    'GET /api/companies/NKE/projection': () => stored,
    'GET /api/companies/NKE/projection/tracking': () => tracking([tracked('growth')]),
    'GET /api/companies/NKE/verdict': noVerdict,
    'PUT /api/companies/NKE/projection/cases/base/values': () => (stored = edited),
  })

  await page.goto('/companies/NKE/projection')
  await expect(page.getByRole('heading', { level: 1, name: 'NKE' })).toBeFocused()
  const summary = page.getByRole('table', { name: 'The three cases' })
  await expect(summary).toContainText('+8.4%')

  const cell = page.getByRole('button', { name: 'Growth, FY2027: 3.0%' })
  await tabTo(page, cell, 40)
  await page.keyboard.press('Enter')
  await page.keyboard.type('4')
  await page.keyboard.press('Enter')

  await expect(summary).toContainText('+6.2%')
  await expect(cell).toBeFocused()
  expect(await sidewaysScroll(page)).toBe(0)
  await page.getByRole('button', { name: 'Growth, FY2031: 2.0%' }).click()
  await expect(page.getByRole('textbox', { name: 'Growth, FY2031' })).toBeFocused()
  expect(await sidewaysScroll(page)).toBe(0)
  await page.keyboard.press('Escape')
  await expect(page.getByRole('button', { name: 'Growth, FY2031: 2.0%' })).toBeFocused()

  const table = page.getByRole('region', { name: 'Base case projection' })
  expect(await table.evaluate((region) => region.scrollLeft), 'the years have scrolled').toBeGreaterThan(0)
  const labels = (await page.getByRole('rowheader', { name: /^Growth/ }).first().boundingBox())!
  expect(labels.x, 'the labels stay in view').toBeGreaterThanOrEqual((await table.boundingBox())!.x)
  for (const year of ['FY2030', 'FY2029', 'FY2028', 'FY2027']) {
    await page.keyboard.press('Shift+Tab')
    const focused = page.getByRole('button', { name: `Growth, ${year}` })
    await expect(focused).toBeFocused()
    expect((await focused.boundingBox())!.x, `${year} is clear of the labels`).toBeGreaterThanOrEqual(
      labels.x + labels.width - 1,
    )
  }
  expect(elsewhere, 'requests to another origin').toEqual([])
  expect(unmocked, 'api calls without a mock').toEqual([])
})

test('have a projection proposed at phone width', async ({ page, baseURL }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  let started = false
  let ended = false
  let finish = () => {}
  const released = new Promise<void>((resolve) => (finish = resolve))
  const proposing = () => ({ ...run(9, ended ? 'completed' : 'running'), kind: 'propose_projection' })
  const reasoned = projection({
    lens: 'quality-growth',
    rationale: 'Returns on capital stay above the cost of the money the company borrows to open its stores.',
    nodes: projection().nodes.map((node) =>
      node.name === 'growth' ? { ...node, basis: 'Stores open at the pace the annual report gives.' } : node,
    ),
  })
  const { elsewhere, unmocked } = await answerFromTheMocks(page, new URL(baseURL!).origin, {
    ...COMPANY,
    'GET /api/runs': () => ({ runs: started && !ended ? [proposing()] : [], more: 0 }),
    'GET /api/runs/9': proposing,
    'GET /api/run-kinds': () => ({
      kinds: [{ kind: 'propose_projection', default_budget_usd: 5 }],
      budget_limit_usd: 50,
    }),
    'POST /api/runs': () => {
      started = true
      return proposing()
    },
    'GET /api/companies/NKE/projection/tracking': () => tracking([tracked('growth')]),
    'GET /api/companies/NKE/verdict': noVerdict,
  })
  await page.route('**/api/companies/NKE/projection', (route) =>
    ended ? route.fulfill({ json: reasoned }) : route.fulfill({ status: 404, json: { error: 'NKE has no projection' } }),
  )
  await page.route('**/api/runs/9/events/stream**', async (route) => {
    await released
    ended = true
    await route.fulfill({ contentType: 'text/event-stream', body: 'event: end\ndata: {}\n\n' })
  })

  await page.goto('/companies/NKE/projection')
  await expect(page.getByText('No projection yet.')).toBeVisible()
  await tabTo(page, page.getByRole('button', { name: 'Propose projection' }))
  await page.keyboard.press('Enter')
  const dialog = page.getByRole('dialog', { name: 'Propose projection' })
  await expect(dialog.getByRole('spinbutton', { name: 'Budget, in estimated dollars' })).toHaveValue('5')
  await tabTo(page, dialog.getByRole('button', { name: 'Start' }))
  await page.keyboard.press('Enter')

  const progress = page.getByRole('region', { name: /^NKE/ })
  await expect(progress.getByRole('heading', { level: 2 })).toBeFocused()
  expect(await sidewaysScroll(page), 'sideways scroll while the run works').toBeLessThanOrEqual(0)

  finish()

  await expect(page.getByText('Lens: quality-growth')).toBeVisible()
  await expect(page.getByText('Stores open at the pace the annual report gives.')).toBeVisible()
  await expect(progress).toBeVisible()
  await page.getByRole('button', { name: 'Close assistant' }).click()
  await expect(page.getByRole('button', { name: 'Propose again' })).toBeVisible()
  await expect(page.getByRole('link', { name: 'Discuss' })).toHaveAttribute(
    'href',
    '/companies/NKE/questions?scope=projection',
  )
  expect(await sidewaysScroll(page), 'sideways scroll with the reasoning').toBeLessThanOrEqual(0)

  expect(elsewhere, 'requests to another origin').toEqual([])
  expect(unmocked, 'api calls without a mock').toEqual([])
})

test('get the verdict by keyboard at phone width', async ({ page, baseURL }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  let started = false
  let ended = false
  let finish = () => {}
  const released = new Promise<void>((resolve) => (finish = resolve))
  const judging = () => ({ ...run(9, ended ? 'completed' : 'running'), kind: 'verdict' })
  const { elsewhere, unmocked } = await answerFromTheMocks(page, new URL(baseURL!).origin, {
    ...COMPANY,
    'GET /api/runs': () => ({ runs: started && !ended ? [judging()] : [], more: 0 }),
    'GET /api/runs/9': judging,
    'GET /api/run-kinds': () => ({ kinds: [{ kind: 'verdict', default_budget_usd: 5 }], budget_limit_usd: 50 }),
    'POST /api/runs': () => {
      started = true
      return judging()
    },
    'GET /api/companies/NKE/projection': () =>
      projection({ state: 'settled', settled_at: '2026-12-20T12:00:00+00:00' }),
    'GET /api/companies/NKE/projection/tracking': () => tracking([tracked('growth')]),
    'GET /api/companies/NKE/verdict': () => (ended ? verdict() : noVerdict()),
  })
  await page.route('**/api/runs/9/events/stream**', async (route) => {
    await released
    ended = true
    await route.fulfill({ contentType: 'text/event-stream', body: 'event: end\ndata: {}\n\n' })
  })

  await page.goto('/companies/NKE/projection')
  await expect(page.getByText('No verdict yet.')).toBeVisible()
  await tabTo(page, page.getByRole('link', { name: 'Verdict', exact: true }))
  await page.keyboard.press('Enter')
  await tabTo(page, page.getByRole('button', { name: 'Get verdict' }))
  await page.keyboard.press('Enter')
  const dialog = page.getByRole('dialog', { name: 'Get verdict' })
  await expect(dialog.getByRole('spinbutton', { name: 'Budget, in estimated dollars' })).toHaveValue('5')
  await tabTo(page, dialog.getByRole('button', { name: 'Start' }))
  await page.keyboard.press('Enter')

  const progress = page.getByRole('region', { name: 'NKE · Verdict' })
  await expect(progress.getByRole('heading', { level: 2 })).toBeFocused()
  expect(await sidewaysScroll(page), 'sideways scroll while the run works').toBeLessThanOrEqual(0)

  finish()

  await expect(page.getByText('Investable')).toBeVisible()
  await expect(page.getByText('Management: passes')).toBeVisible()
  await expect(progress).toBeVisible()
  await page.getByRole('button', { name: 'Close assistant' }).click()
  await expect(page.getByRole('button', { name: 'Get verdict' })).toBeVisible()
  expect(await sidewaysScroll(page), 'sideways scroll with the verdict').toBeLessThanOrEqual(0)
  expect(elsewhere, 'requests to another origin').toEqual([])
  expect(unmocked, 'api calls without a mock').toEqual([])
})

test('settling opens projection questions and keeps company drafts separate', async ({ page, baseURL }) => {
  const { unmocked } = await answerFromTheMocks(page, new URL(baseURL!).origin, {
    ...COMPANY,
    'GET /api/companies': () => [],
    'GET /api/runs': () => ({ runs: [], more: 0 }),
    'GET /api/companies/NKE/projection': () => projection(),
    'GET /api/companies/NKE/projection/tracking': () => tracking([tracked('growth')]),
    'GET /api/companies/NKE/verdict': noVerdict,
    'GET /api/companies/NKE/thread': (url) => url.searchParams.get('scope') === 'projection'
      ? thread([group(message(2, 'Why this exit multiple?'))])
      : thread([group(message(1, 'Who runs the company?'))]),
    'POST /api/companies/NKE/thread': () => ({ question_id: 3, message: message(3, 'Why this growth?'), run_id: 103 }),
  })
  await page.goto('/companies/NKE/projection')
  await page.getByRole('button', { name: 'Ask', exact: true }).click()
  const company = page.getByPlaceholder('Ask about NKE…')
  await company.fill('Keep this draft')
  await expect(page.getByText('Who runs the company?')).toBeVisible()
  await page.getByRole('button', { name: 'Close assistant' }).click()

  await page.getByRole('link', { name: 'Discuss' }).click()

  await expect(page.getByRole('radio', { name: 'Projection', exact: true })).toBeChecked()
  await expect(page.getByText('Why this exit multiple?')).toBeVisible()
  await expect(page.getByText('Who runs the company?')).toHaveCount(0)
  const field = page.getByPlaceholder('Ask about the NKE projection…')
  await expect(field).toBeEmpty()
  await field.fill('Why this growth?')
  const sent = page.waitForRequest((request) => request.method() === 'POST' && request.url().endsWith('/thread'))
  await page.getByRole('button', { name: 'Send', exact: true }).click()
  expect((await sent).postDataJSON()).toEqual({ text: 'Why this growth?', scope: 'projection' })
  await page.getByText('Company', { exact: true }).click()
  await expect(company).toHaveValue('Keep this draft')
  expect(unmocked).toEqual([])
})

test('settle an assumption with the agent on a small phone', async ({ page, baseURL }) => {
  await page.setViewportSize({ width: 320, height: 700 })
  const { unmocked } = await answerFromTheMocks(page, new URL(baseURL!).origin, {
    ...COMPANY,
    'GET /api/companies': () => [],
    'GET /api/runs': () => ({ runs: [], more: 0 }),
    'GET /api/companies/NKE/projection': () => projection(),
    'GET /api/companies/NKE/projection/tracking': () => tracking([tracked('growth')]),
    'GET /api/companies/NKE/verdict': noVerdict,
    'GET /api/companies/NKE/thread': () => thread([]),
    'POST /api/companies/NKE/thread': () => ({ question_id: 3, message: message(3, 'Help'), run_id: 103 }),
  })
  await page.goto('/companies/NKE/projection')
  await expect(page.getByRole('table', { name: 'The three cases' })).toBeVisible()
  expect(await sidewaysScroll(page)).toBe(0)

  const name = page.getByRole('button', { name: 'Growth: ask the agent' })
  await name.click()
  const field = page.getByPlaceholder('Ask about the NKE projection…')
  await expect(field).toBeFocused()
  await expect(field).toHaveValue(/Help me settle/)
  await expect(page.getByText('Base case · Growth · FY2027–FY2031')).toBeVisible()
  await page.getByRole('button', { name: 'Remove figures' }).click()
  await expect(field).toHaveValue('')
  await expect(field).toBeFocused()
  await page.getByRole('button', { name: 'Close assistant' }).click()
  await expect(name).toBeFocused()

  await page.getByRole('button', { name: 'Growth, FY2028: 3.0%' }).click()
  await page.getByRole('button', { name: 'Ask the agent' }).click()
  await expect(field).toBeFocused()
  await expect(field).toHaveValue(/Help me settle/)
  await expect(page.getByText('Base case · Growth · FY2028')).toBeVisible()

  const sent = page.waitForRequest((request) => request.method() === 'POST' && request.url().endsWith('/thread'))
  await page.getByRole('button', { name: 'Send', exact: true }).click()
  const body = (await sent).postDataJSON()
  expect(body.scope).toBe('projection')
  expect(body.text).toContain('cases.base.values.growth')
  expect(body.text).toContain('until I explicitly confirm')
  expect(unmocked).toEqual([])
})
