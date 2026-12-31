import { expect, test, type Locator, type Page, type Route } from '@playwright/test'

import type { components } from '../src/api/schema'
import { LOADED, NO_QUESTIONS, NO_RESEARCH, NO_UPDATE } from './support.ts'

type Schemas = components['schemas']

const sizes = { glance: { w: 3, h: 10 }, trend: { w: 6, h: 30 }, all_data: { w: 12, h: 50 } }

const panel = (id: number, title: string): Schemas['PanelAnswer'] => ({
  id,
  key: title.toLowerCase(),
  type: 'line',
  title,
  level: 'trend',
  tab: 'overview',
  basis: 'switches',
  sizes,
  series: [],
  stacked: false,
  table: null,
  argument: null,
  origin: 'template',
  hidden: false,
  broken: null,
})

const PANELS = [panel(1, 'Revenue'), panel(2, 'Margin'), panel(3, 'Returns')]

const TABS: Schemas['LayoutAnswer']['tabs'] = [
  { key: 'overview', label: 'Overview' },
  { key: 'cash-debt', label: 'Cash & debt' },
]

type Arrangement = { order?: number[]; panels?: { panel_id: number; tab?: Schemas['TabName']['key'] }[]; reset?: boolean }

/** A mocked api that keeps each company's order and tabs, as the service does. */
async function answerFromTheMocks(page: Page) {
  const asStored = () => PANELS.map((each) => ({ ...each }))
  const pages: Record<string, Schemas['PanelAnswer'][]> = { NKE: asStored(), DECK: asStored() }
  const unmocked: string[] = []

  const layout = (company: string): Schemas['LayoutAnswer'] => ({
    company,
    template: { id: 1, name: 'Standard', is_default: true },
    grid: { columns: 12 },
    latest_periods: { FY: { label: 'FY2026', period_end: '2026-05-31' }, Q: null },
    tabs: TABS,
    panels: pages[company],
    hidden: [],
    defaults: PANELS.map(({ id, level, tab }) => ({ id, level, tab })),
    more: 0,
  })

  /** A panel moved to a tab stands last, unless the save also says the order. */
  function arrange(company: string, { order, panels = [], reset }: Arrangement) {
    let stored = reset ? asStored() : pages[company]
    for (const { panel_id, tab } of panels) {
      if (!tab) continue
      const moved = { ...stored.find((each) => each.id === panel_id)!, tab }
      stored = [...stored.filter((each) => each.id !== panel_id), moved]
    }
    pages[company] = order ? order.map((id) => stored.find((each) => each.id === id)!) : stored
  }

  const standard = { id: 1, name: 'Standard', is_default: true }
  const summary: Schemas['TemplateSummary'] = { ...standard, panels: PANELS.length, companies: 2 }
  const template: Schemas['TemplateAnswer'] = {
    ...standard,
    companies: ['DECK', 'NKE'],
    grid: { columns: 12 },
    panels: PANELS,
  }

  await page.route('**/api/**', async (route: Route) => {
    const request = route.request()
    const { pathname } = new URL(request.url())
    const [, , , company, part] = pathname.split('/')
    if (pathname === '/api/layout-templates') return route.fulfill({ json: { templates: [summary], more: 0 } })
    if (pathname === '/api/layout-templates/1') return route.fulfill({ json: template })
    if (part === 'layout') {
      if (request.method() === 'PUT') arrange(company, request.postDataJSON())
      return route.fulfill({ json: layout(company) })
    }
    if (pathname === `/api/companies/${company}`) {
      return route.fulfill({
        json: { ticker: company, name: company, ...LOADED, jobs: [], gaps: { groups: [] }, waiting: [], year_end_changes: [] },
      })
    }
    if (part === 'panels') return route.fulfill({ status: 500, json: { error: 'no data in this path' } })
    if (pathname === '/api/runs') return route.fulfill({ json: { runs: [], more: 0 } })
    if (pathname === '/api/tables/price_history') return route.fulfill({ json: { rows: [] } })
    if (pathname === '/api/tables/peer_links') return route.fulfill({ json: { rows: [] } })
    if (part === 'research') return route.fulfill({ json: NO_RESEARCH })
    if (part === 'quarter-update') return route.fulfill({ json: { ...NO_UPDATE, company } })
    if (part === 'notebook') return route.fulfill({ json: { edits: [] } })
    if (part === 'thread') return route.fulfill({ json: { ...NO_QUESTIONS, company } })
    if (pathname === '/api/companies') return route.fulfill({ json: [] })
    unmocked.push(pathname)
    return route.abort()
  })

  return { unmocked }
}

async function tabTo(page: Page, target: Locator) {
  await expect(target).toBeVisible()
  for (let presses = 0; presses < 30; presses++) {
    await page.keyboard.press('Tab')
    if (await target.evaluate((element) => element === document.activeElement)) return
  }
  throw new Error(`Tab never reached ${target}`)
}

const titles = (page: Page) => page.locator('main [id^="panel-"] :is(h2, h3)').filter({ visible: true })

const actions = (page: Page) => page.getByRole('button', { name: 'Company actions' })

async function openArrange(page: Page) {
  await actions(page).press('Enter')
  await page.getByRole('link', { name: 'Arrange panels' }).press('Enter')
}

test('move a panel on NKE by keyboard, save, reload, see it where it was put', async ({ page }) => {
  const { unmocked } = await answerFromTheMocks(page)

  await page.goto('/companies/NKE')
  await expect(titles(page)).toHaveText(['Revenue', 'Margin', 'Returns'])
  await openArrange(page)
  await expect(page.getByRole('heading', { level: 1, name: 'Arrange panels' })).toBeFocused()

  const handle = page.getByRole('button', { name: 'Move Returns', exact: true })
  await tabTo(page, handle)
  await page.keyboard.press('ArrowUp')
  await page.keyboard.press('ArrowUp')
  await expect(handle).toBeFocused()
  await expect(page.getByText('Returns, position 1 of 3')).toBeAttached()

  await page.getByRole('button', { name: 'Done' }).press('Enter')
  await expect(actions(page)).toBeFocused()

  await page.reload()
  await expect(titles(page)).toHaveText(['Returns', 'Revenue', 'Margin'])

  await page.goto('/companies/DECK')
  await expect(titles(page)).toHaveText(['Revenue', 'Margin', 'Returns'])

  expect(unmocked, 'api calls without a mock').toEqual([])
})

test('move a panel on NKE to another tab by keyboard, reload, reset', async ({ page }) => {
  const { unmocked } = await answerFromTheMocks(page)

  await page.goto('/companies/NKE/arrange')
  await page.getByRole('button', { name: 'Move Margin', exact: true }).press('Enter')
  const destination = page.getByRole('combobox', { name: 'Move to subject' })
  await destination.focus()
  await destination.selectOption('Cash & debt')
  await expect(page.getByRole('combobox', { name: 'Subject', exact: true })).toHaveValue('cash-debt')
  await expect(destination).toBeFocused()
  await expect(page.getByText('Margin moved to Cash & debt')).toBeAttached()

  await page.getByRole('button', { name: 'Done' }).press('Enter')
  await expect(page).toHaveURL(/\/companies\/NKE#cash-debt$/)
  await expect(titles(page)).toHaveText(['Margin'])

  await page.reload()
  await expect(titles(page)).toHaveText(['Margin'])
  await page.getByRole('link', { name: 'Overview', exact: true }).first().press('Enter')
  await expect(titles(page)).toHaveText(['Revenue', 'Returns'])

  await openArrange(page)
  await expect(page.getByRole('combobox', { name: 'Subject', exact: true })).toHaveValue('overview')
  await page.getByRole('button', { name: 'Reset' }).press('Enter')
  await page.getByRole('button', { name: 'Done' }).press('Enter')
  await expect(titles(page)).toHaveText(['Revenue', 'Margin', 'Returns'])
  await expect(page.getByRole('link', { name: 'Cash & debt' })).toHaveCount(0)

  expect(unmocked, 'api calls without a mock').toEqual([])
})
