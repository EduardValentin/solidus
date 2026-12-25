import { expect, test, type Locator, type Page, type Route } from '@playwright/test'

import type { components } from '../src/api/schema'

type Schemas = components['schemas']

const sizes = { glance: { w: 3, h: 10 }, trend: { w: 6, h: 30 }, all_data: { w: 12, h: 50 } }

const panel = (id: number, title: string): Schemas['PanelAnswer'] => ({
  id,
  key: title.toLowerCase(),
  type: 'line',
  title,
  level: 'trend',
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

/** A mocked api that keeps each company's order, as the service does. */
async function answerFromTheMocks(page: Page) {
  const orders: Record<string, number[]> = { NKE: [1, 2, 3], DECK: [1, 2, 3] }
  const unmocked: string[] = []

  const layout = (company: string): Schemas['LayoutAnswer'] => ({
    company,
    template: { id: 1, name: 'Standard', is_default: true },
    grid: { columns: 12 },
    panels: orders[company].map((id) => PANELS[id - 1]),
    hidden: [],
    defaults: PANELS.map(({ id, level }) => ({ id, level })),
    more: 0,
  })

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
      if (request.method() === 'PUT') orders[company] = request.postDataJSON().order
      return route.fulfill({ json: layout(company) })
    }
    if (pathname === `/api/companies/${company}`) {
      return route.fulfill({
        json: { ticker: company, name: company, jobs: [], gaps: { line_items: [], breakdowns: [] }, waiting: [] },
      })
    }
    if (part === 'panels') return route.fulfill({ status: 500, json: { error: 'no data in this path' } })
    if (pathname === '/api/runs') return route.fulfill({ json: { runs: [], more: 0 } })
    if (pathname === '/api/tables/peer_links') return route.fulfill({ json: { rows: [] } })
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

const titles = (page: Page) => page.getByRole('main').getByRole('heading', { level: 2 })

test('move a panel on NKE by keyboard, save, reload, see it where it was put', async ({ page }) => {
  const { unmocked } = await answerFromTheMocks(page)

  await page.goto('/companies/NKE')
  await expect(titles(page)).toHaveText(['Revenue', 'Margin', 'Returns', 'Peers'])
  await tabTo(page, page.getByRole('link', { name: 'Arrange' }))
  await page.keyboard.press('Enter')
  await expect(page.getByRole('heading', { level: 1, name: 'Arrange panels' })).toBeFocused()

  const handle = page.getByRole('button', { name: 'Move Returns', exact: true })
  await tabTo(page, handle)
  await page.keyboard.press('ArrowUp')
  await page.keyboard.press('ArrowUp')
  await expect(handle).toBeFocused()
  await expect(page.getByText('Returns, position 1 of 3')).toBeAttached()

  await page.getByRole('button', { name: 'Done' }).press('Enter')
  await expect(page.getByRole('link', { name: 'Arrange' })).toBeFocused()

  await page.reload()
  await expect(titles(page)).toHaveText(['Returns', 'Revenue', 'Margin', 'Peers'])

  await page.goto('/companies/DECK')
  await expect(titles(page)).toHaveText(['Revenue', 'Margin', 'Returns', 'Peers'])

  expect(unmocked, 'api calls without a mock').toEqual([])
})
