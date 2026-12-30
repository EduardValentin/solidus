import { expect, test } from '@playwright/test'

import type { components } from '../src/api/schema'
import { answerFromTheMocks, NO_PROJECTIONS, sidewaysScroll, tabTo } from './support.ts'

type Schemas = components['schemas']

const MATCH: Schemas['SearchMatch'] = { ticker: 'NKE', name: 'NIKE, Inc.', loaded: false }

const job = (status: string, progress: string | null = null): Schemas['JobAnswer'] => ({
  id: 7,
  kind: 'load_company',
  company: 'NKE',
  status,
  progress,
  error: null,
  created_at: '2026-12-25T12:00:00Z',
  started_at: null,
  finished_at: null,
})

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
  revenue: { years: [{ fiscal_year: 2026, value: 46_400_000_000 }], growth_pct: 0.2, compared_with: 2025, last_known: null },
}

test('search, load a company, see it in the list', async ({ page, baseURL }) => {
  const jobStates = [job('running', 'Collecting statements'), job('done')]
  let loaded = false
  const { elsewhere, unmocked } = await answerFromTheMocks(page, new URL(baseURL!).origin, {
    'GET /api/companies': () => (loaded ? [NIKE] : []),
    'GET /api/projections': () => NO_PROJECTIONS,
    'GET /api/runs': () => ({ runs: [], more: 0 }),
    'GET /api/companies/search': () => [{ ...MATCH, loaded }],
    'POST /api/companies/NKE/load': () => job('queued'),
    'GET /api/jobs/7': () => {
      const state = jobStates.length > 1 ? jobStates.shift()! : jobStates[0]
      loaded = state.status === 'done'
      return state
    },
  })

  await page.goto('/')
  await expect(page.getByRole('heading', { level: 1, name: 'Companies' })).toBeFocused()
  await expect(page.getByText(/No companies yet/)).toBeVisible()

  await tabTo(page, page.getByRole('button', { name: 'Search', exact: true }))
  await page.keyboard.press('Enter')
  await tabTo(page, page.getByRole('searchbox', { name: 'Company or ticker' }))
  await page.keyboard.type('nik')
  await tabTo(page, page.getByRole('button', { name: /NKE.*NIKE, Inc/ }))
  await page.keyboard.press('Enter')

  await expect(page.getByRole('dialog').getByText('Collecting statements')).toBeVisible()
  await page.keyboard.press('Escape')
  await expect(page.getByRole('rowheader', { name: /NKE/ })).toBeVisible()
  await expect(page.getByRole('cell', { name: /\$46\.4B/ })).toBeVisible()

  const geistLoaded = await page.evaluate(async () => {
    await document.fonts.ready
    return [...document.fonts].some((face) => face.family.replaceAll('"', '') === 'Geist Variable' && face.status === 'loaded')
  })
  expect(geistLoaded, 'document.fonts holds a loaded Geist Variable').toBe(true)
  expect(elsewhere, 'requests to another origin').toEqual([])
  expect(unmocked, 'api calls without a mock').toEqual([])
})

test('the companies list does not scroll sideways at 390 px', async ({ page, baseURL }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  const long = { ...NIKE, ticker: 'BRK.B', name: 'Berkshire Hathaway Incorporated and Consolidated Subsidiaries' }
  await answerFromTheMocks(page, new URL(baseURL!).origin, { 'GET /api/companies': () => [NIKE, long] })

  await page.goto('/')
  await expect(page.getByRole('rowheader', { name: /BRK\.B/ })).toBeVisible()

  expect(await sidewaysScroll(page)).toBe(0)
})

const PROJECTED: Schemas['ProjectionListAnswer'] = {
  rule: '',
  total: 1,
  more: 0,
  projections: [
    {
      company: 'NKE',
      name: 'NIKE, Inc.',
      state: 'proposed',
      settled_at: null,
      base_fiscal_year: 2025,
      cases: [{ case: 'base', yearly_return_pct: 8.4, share_price: 112, counts: { ahead: 2, on_track: 3, behind: 1, no_data: 0 } }],
    },
  ],
}

for (const width of [393, 800, 1440])
  test(`an up-to-date row shows its base case and tracking at ${width} px`, async ({ page, baseURL }) => {
    await page.setViewportSize({ width, height: 852 })
    await answerFromTheMocks(page, new URL(baseURL!).origin, {
      'GET /api/companies': () => [NIKE],
      'GET /api/projections': () => PROJECTED,
    })

    await page.goto('/')

    const row = page.getByRole('row', { name: /NKE/ })
    await expect(row.getByRole('link', { name: /\+8\.4% a year/ })).toBeVisible()
    await row.getByRole('button', { name: 'Tracking for NKE' }).click()
    await expect(page.getByRole('dialog', { name: 'NKE notes' })).toContainText('2 ahead, 3 on track, 1 behind')
    expect(await sidewaysScroll(page)).toBe(0)
  })
