import { expect, test, type Page } from '@playwright/test'

import type { components } from '../src/api/schema'
import { LOADED, NO_QUESTIONS, NO_RESEARCH, NO_UPDATE } from './support.ts'
import { sidewaysScroll, tabTo } from './support'

type Schemas = components['schemas']
type Panel = Schemas['PanelAnswer']

const grid = { columns: 12 }
const sizes = { glance: { w: 3 }, trend: { w: 6 }, all_data: { w: 12 } }

const panel = (id: number, title: string, origin = 'template'): Panel => ({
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
  origin,
  hidden: false,
  broken: null,
})

const NOT_COPIED = 'Stores shows kpi stores_opened, which only NKE has'

/** A mocked api that keeps the templates and which one each company follows, as the service does. */
async function answerFromTheMocks(page: Page) {
  const templates = [
    { id: 1, name: 'Standard', is_default: true, panels: [panel(1, 'Revenue'), panel(2, 'Margin'), panel(3, 'Returns')] },
  ]
  const follows: Record<string, number> = { NKE: 1, DECK: 1 }
  const own: Record<string, Panel[]> = { NKE: [panel(9, 'Stores', 'company')], DECK: [] }
  const unmocked: string[] = []

  const templateOf = (id: number) => templates.find((each) => each.id === id)!
  const companiesOf = (id: number) => Object.keys(follows).filter((company) => follows[company] === id)
  const template = (id: number): Schemas['TemplateAnswer'] => ({
    ...templateOf(id),
    companies: companiesOf(id).sort(),
    grid,
  })
  const list = (): Schemas['TemplateListAnswer'] => ({
    templates: templates.map((each) => ({
      ...each,
      panels: each.panels.length,
      companies: companiesOf(each.id).length,
    })),
    more: 0,
  })
  const layout = (company: string): Schemas['LayoutAnswer'] => {
    const { id, name, is_default, panels } = templateOf(follows[company])
    const shown = [...panels, ...own[company]]
    return {
      company,
      template: { id, name, is_default },
      grid,
      latest_periods: { FY: null, Q: null },
      tabs: [{ key: 'overview', label: 'Overview' }],
      panels: shown,
      hidden: [],
      defaults: shown.map((each) => ({ id: each.id, level: each.level, tab: each.tab })),
      more: 0,
    }
  }

  function saveAsTemplate(company: string, name: string): Schemas['SavedTemplateAnswer'] {
    const panels = templateOf(follows[company]).panels.map((each) => ({ ...each, id: each.id + 10 }))
    templates.push({ id: 2, name, is_default: false, panels })
    return { ...template(2), not_copied: [{ key: 'stores', title: 'Stores', reason: NOT_COPIED }] }
  }

  function arrangeTemplate(id: number, order: number[]) {
    const changed = templateOf(id)
    changed.panels = order.map((each) => changed.panels.find((kept) => kept.id === each)!)
    return template(id)
  }

  await page.route('**/api/**', async (route) => {
    const request = route.request()
    const { pathname } = new URL(request.url())
    const asked = `${request.method()} ${pathname}`
    const [, , , company, part] = pathname.split('/')

    if (asked === 'GET /api/layout-templates') return route.fulfill({ json: list() })
    if (asked === 'GET /api/layout-templates/1') return route.fulfill({ json: template(1) })
    if (asked === 'GET /api/layout-templates/2') return route.fulfill({ json: template(2) })
    if (asked === 'PUT /api/layout-templates/2') {
      return route.fulfill({ json: arrangeTemplate(2, request.postDataJSON().order) })
    }
    if (asked === 'POST /api/companies/NKE/layout/save-as-template') {
      return route.fulfill({ json: saveAsTemplate(company, request.postDataJSON().name) })
    }
    if (asked === `PUT /api/companies/${company}/layout-template`) {
      follows[company] = request.postDataJSON().template_id
      return route.fulfill({ json: layout(company) })
    }
    if (asked === `GET /api/companies/${company}/research`) return route.fulfill({ json: NO_RESEARCH })
    if (asked === `GET /api/companies/${company}/quarter-update`) return route.fulfill({ json: NO_UPDATE })
    if (asked === `GET /api/companies/${company}/notebook`) return route.fulfill({ json: { edits: [] } })
    if (asked === `GET /api/companies/${company}/thread`) return route.fulfill({ json: { ...NO_QUESTIONS, company } })
    if (asked === 'GET /api/companies') return route.fulfill({ json: [] })
    if (asked === `GET /api/companies/${company}/layout`) return route.fulfill({ json: layout(company) })
    if (asked === `GET /api/companies/${company}`) {
      return route.fulfill({
        json: { ticker: company, name: company, ...LOADED, jobs: [], gaps: { groups: [] }, waiting: [], year_end_changes: [] },
      })
    }
    if (part === 'panels') return route.fulfill({ status: 500, json: { error: 'no data in this path' } })
    if (asked === 'GET /api/runs') return route.fulfill({ json: { runs: [], more: 0 } })
    if (asked === 'GET /api/tables/price_history') return route.fulfill({ json: { rows: [] } })
    if (asked === 'GET /api/tables/peer_links') return route.fulfill({ json: { rows: [] } })
    unmocked.push(asked)
    return route.abort()
  })

  return { unmocked }
}

const titles = (page: Page) => page.locator('main [id^="panel-"] :is(h2, h3)').filter({ visible: true })

/** Picks an option of a native select by typing its first letters, as a keyboard user does. */
async function pickByKeyboard(page: Page, label: string, option: string) {
  const select = page.getByRole('combobox', { name: label, exact: true })
  await tabTo(page, select, 40)
  await page.keyboard.type(option)
  await expect(select.locator('option:checked')).toHaveText(option)
}

for (const width of [1440, 390]) {
  test(`save NKE's page as a template, choose it for another company, move a panel in the template, and see both pages change, at ${width} pixels`, async ({
    page,
  }) => {
    await page.setViewportSize({ width, height: 900 })
    const { unmocked } = await answerFromTheMocks(page)

    await page.goto('/companies/NKE/arrange')
    await tabTo(page, page.getByRole('button', { name: 'Save as template' }), 40)
    await page.keyboard.press('Enter')
    const dialog = page.getByRole('dialog', { name: 'Save as template' })
    await dialog.getByLabel('Name').press('R')
    await page.keyboard.type('etail')
    await page.keyboard.press('Enter')
    await expect(dialog.getByText(NOT_COPIED)).toBeVisible()
    await tabTo(page, dialog.getByRole('button', { name: 'Use this template for NKE' }))
    await page.keyboard.press('Enter')
    await expect(page.getByText('NKE now uses Retail.')).toBeVisible()

    await page.goto('/companies/DECK/arrange')
    await pickByKeyboard(page, 'Template', 'Retail')
    await expect(page.getByText('DECK now uses Retail.')).toBeVisible()
    await expect(page.getByText('2 companies use Retail.')).toBeVisible()

    await pickByKeyboard(page, 'Apply to', 'The template')
    const save = page.getByRole('button', { name: 'Save for 2 companies' })
    await expect(save).toBeVisible()
    expect(await sidewaysScroll(page)).toBe(0)
    await page.getByRole('button', { name: 'Move Returns', exact: true }).focus()
    await page.keyboard.press('ArrowUp')
    await page.keyboard.press('ArrowUp')
    await save.press('Enter')

    await expect(page.getByRole('button', { name: 'Company actions' })).toBeFocused()
    await expect(titles(page)).toHaveText(['Returns', 'Revenue', 'Margin'])
    await page.goto('/companies/NKE')
    await expect(titles(page)).toHaveText(['Returns', 'Revenue', 'Margin', 'Stores'])

    expect(unmocked, 'api calls without a mock').toEqual([])
  })
}
