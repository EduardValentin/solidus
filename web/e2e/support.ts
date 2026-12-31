import { expect, type Locator, type Page, type Route } from '@playwright/test'

import type { components } from '../src/api/schema'

export const NO_PROJECTIONS: components['schemas']['ProjectionListAnswer'] = {
  rule: '',
  projections: [],
  total: 0,
  more: 0,
}

export const NO_RESEARCH: components['schemas']['ResearchList'] = {
  latest: null,
  items: [],
  more: 0,
}

export const NO_UPDATE: components['schemas']['QuarterUpdatePreview'] = {
  company: 'NKE',
  offered: false,
  reason: 'NKE has no research yet; start a research run first',
  quarter: 'FY2027Q1',
  period_end: '2026-08-31',
  sections: [],
  judgments: [],
  kpis_waiting: [],
  annual_report_items: 0,
  annual_report_note: null,
  budget_usd: 5,
}

export const run = (id: number, status: components['schemas']['Run']['status']): components['schemas']['Run'] => ({
  id,
  kind: 'single_agent',
  company: 'NKE',
  request: {},
  status,
  status_label: status,
  error: null,
  result: null,
  conversation: null,
  budget_usd: 2,
  estimated_usd: 0,
  estimate_note: '',
  usage: [],
  steps: [],
  cancel_requested: false,
  created_at: '2026-12-26T12:00:00Z',
  started_at: '2026-12-26T12:00:01Z',
  finished_at: null,
  last_event: 0,
})

export const NO_QUESTIONS: components['schemas']['Thread'] = { company: 'NKE', working: null, groups: [], more: 0 }

/** What a company page needs of the status to draw what only a loaded company has. */
export const LOADED = { depth: 'loaded', loaded_at: '2026-12-25T12:00:00Z' } as const

type Mocks = Record<string, (url: URL) => unknown>

/** Answers every api call from `mocks`, keyed by method and path, and records what left that plan. */
export async function answerFromTheMocks(page: Page, origin: string, mocks: Mocks) {
  const elsewhere: string[] = []
  const unmocked: string[] = []

  await page.route('**/*', async (route: Route) => {
    const request = route.request()
    const url = new URL(request.url())
    if (url.origin !== origin) {
      elsewhere.push(url.href)
      return route.abort()
    }
    if (!url.pathname.startsWith('/api/')) return route.continue()
    const asked = `${request.method()} ${url.pathname}`
    if (request.method() === 'GET' && url.pathname.endsWith('/notebook') && !mocks[asked]) return route.fulfill({ json: { edits: [] } })
    if (asked === 'GET /api/tables/price_history' && !mocks[asked]) return route.fulfill({ json: { rows: [] } })
    if (!mocks[asked]) {
      unmocked.push(asked)
      return route.abort()
    }
    return route.fulfill({ json: mocks[asked](url) })
  })

  return { elsewhere, unmocked }
}

export async function tabTo(page: Page, target: Locator, most = 20) {
  await expect(target).toBeVisible()
  for (let presses = 0; presses < most; presses++) {
    await page.keyboard.press('Tab')
    if (await target.evaluate((element) => element === document.activeElement)) return
  }
  throw new Error(`Tab never reached ${target}`)
}

/** How far the page reaches past its own width. */
export const sidewaysScroll = (page: Page) =>
  page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)
