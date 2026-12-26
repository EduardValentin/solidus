import { expect, test } from '@playwright/test'

import type { components } from '../src/api/schema'
import { answerFromTheMocks, NO_PROJECTIONS, sidewaysScroll, tabTo } from './support.ts'

type Schemas = components['schemas']

const TOTAL: Schemas['UsageTotal'] = {
  runs: 1,
  usage: [
    {
      model: 'alpha-model',
      input_tokens: 32400,
      output_tokens: 1200,
      cache_read_tokens: 50000,
      cache_write_tokens: 700,
    },
  ],
  estimated_usd: 6.5,
}

const report = (company: string | null): Schemas['UsageReport'] => ({
  company,
  runs: [
    {
      run_id: 1,
      kind: 'single_agent',
      work: 'single_agent/data-collector',
      company: 'NKE',
      ran_at: '2026-12-25T12:00:00+00:00',
      finished_at: null,
      status: 'cancelled',
      status_label: 'cancelled',
      usage: TOTAL.usage,
      estimated_usd: TOTAL.estimated_usd,
    },
  ],
  more: false,
  totals: {
    all: TOTAL,
    by_company: [{ company: 'NKE', ...TOTAL }],
    by_kind: [{ work: 'single_agent/data-collector', ...TOTAL }],
  },
  estimate_note: 'estimated at API list prices; the subscription is not charged per run',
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
  revenue: null,
}

test('opens usage and filters by a company', async ({ page, baseURL }) => {
  const { elsewhere, unmocked } = await answerFromTheMocks(page, new URL(baseURL!).origin, {
    'GET /api/companies': () => [NIKE],
    'GET /api/projections': () => NO_PROJECTIONS,
    'GET /api/runs': () => ({ runs: [], more: 0 }),
    'GET /api/usage': (url) => report(url.searchParams.get('company')),
  })

  await page.goto('/')
  await tabTo(page, page.getByRole('link', { name: 'Runs', exact: true }))
  await page.keyboard.press('Enter')
  await expect(page.getByRole('heading', { level: 1, name: 'Runs', exact: true })).toBeFocused()
  await tabTo(page, page.getByRole('link', { name: 'Usage' }))
  await page.keyboard.press('Enter')
  await expect(page.getByRole('heading', { level: 1, name: 'Usage' })).toBeFocused()
  await expect(page.getByRole('table', { name: /^Per company/ })).toBeVisible()

  const company = page.getByRole('combobox', { name: 'Company' })
  await expect(company.getByRole('option', { name: 'NKE' })).toBeAttached()
  await tabTo(page, company)
  await page.keyboard.type('NKE')

  await expect(page).toHaveURL(/\/usage\?company=NKE$/)
  await expect(page.getByRole('table', { name: /^Per company/ })).toBeHidden()
  await page.reload()
  await expect(page.getByRole('combobox', { name: 'Company' })).toHaveValue('NKE')
  await expect(page.getByRole('cell', { name: /cancelled/i })).toBeVisible()
  for (const width of [390, 1440]) {
    await page.setViewportSize({ width, height: 800 })
    const runs = page.getByRole('region', { name: 'Runs', exact: true })
    const [shown, cell] = await Promise.all([runs.boundingBox(), runs.getByRole('cell', { name: '$6.50' }).boundingBox()])
    expect(cell!.x + cell!.width, `price inside the table's box at ${width}`).toBeLessThanOrEqual(shown!.x + shown!.width)
  }
  expect(elsewhere, 'requests to another origin').toEqual([])
  expect(unmocked, 'api calls without a mock').toEqual([])
})

test('the usage page does not scroll sideways at 390 px', async ({ page, baseURL }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await answerFromTheMocks(page, new URL(baseURL!).origin, {
    'GET /api/companies': () => [NIKE],
    'GET /api/usage': () => ({ ...report(null), more: true }),
  })

  await page.goto('/usage')
  await expect(page.getByRole('table', { name: /^Runs/ })).toBeVisible()

  expect(await sidewaysScroll(page)).toBe(0)
})
