import { expect, test, type Locator, type Page, type Route } from '@playwright/test'

import type { components } from '../src/api/schema'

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
  revenue: { years: [{ fiscal_year: 2026, value: 46_400_000_000 }], growth_pct: 0.2 },
}

async function answerFromTheMocks(page: Page, origin: string) {
  const elsewhere: string[] = []
  const unmocked: string[] = []
  const jobStates = [job('running', 'Collecting statements'), job('done')]
  let loaded = false

  const mocks: Record<string, () => unknown> = {
    'GET /api/companies': () => (loaded ? [NIKE] : []),
    'GET /api/runs': () => ({ runs: [], more: 0 }),
    'GET /api/companies/search': () => [{ ...MATCH, loaded }],
    'POST /api/companies/NKE/load': () => job('queued'),
    'GET /api/jobs/7': () => {
      const state = jobStates.length > 1 ? jobStates.shift()! : jobStates[0]
      loaded = state.status === 'done'
      return state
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
    const asked = `${request.method()} ${url.pathname}`
    if (!mocks[asked]) {
      unmocked.push(asked)
      return route.abort()
    }
    return route.fulfill({ json: mocks[asked]() })
  })

  return { elsewhere, unmocked }
}

async function tabTo(page: Page, target: Locator) {
  await expect(target).toBeVisible()
  for (let presses = 0; presses < 20; presses++) {
    await page.keyboard.press('Tab')
    if (await target.evaluate((element) => element === document.activeElement)) return
  }
  throw new Error(`Tab never reached ${target}`)
}

test('search, load a company, see it in the list', async ({ page, baseURL }) => {
  const { elsewhere, unmocked } = await answerFromTheMocks(page, new URL(baseURL!).origin)

  await page.goto('/')
  await expect(page.getByRole('heading', { level: 1, name: 'Companies' })).toBeFocused()
  await expect(page.getByText('No company yet. Add one below.')).toBeVisible()

  await tabTo(page, page.getByText('Add a company', { exact: true }))
  await page.keyboard.press('Enter')
  await tabTo(page, page.getByRole('searchbox', { name: 'Search SEC companies' }))
  await page.keyboard.type('nik')
  await tabTo(page, page.getByRole('button', { name: 'Load NIKE, Inc.' }))
  await page.keyboard.press('Enter')

  await expect(page.getByText('Collecting statements')).toBeVisible()
  await expect(page.getByRole('rowheader', { name: /NKE/ })).toBeVisible()
  await expect(page.getByRole('cell', { name: /\$46\.4B/ })).toBeVisible()

  const interLoaded = await page.evaluate(async () => {
    await document.fonts.ready
    return [...document.fonts].some((face) => face.family.replaceAll('"', '') === 'Inter' && face.status === 'loaded')
  })
  expect(interLoaded, 'document.fonts holds a loaded Inter').toBe(true)
  expect(elsewhere, 'requests to another origin').toEqual([])
  expect(unmocked, 'api calls without a mock').toEqual([])
})
