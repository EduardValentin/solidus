import { expect, test } from '@playwright/test'

import { noVerdict, projection, tracked, tracking } from '../src/features/projection/testing.ts'
import { group, message, thread } from '../src/features/thread/testing.ts'
import { answerFromTheMocks, LOADED, NO_UPDATE, NO_RESEARCH, sidewaysScroll } from './support.ts'

for (const width of [320, 393, 820, 1024, 1440]) {
  test(`ask beside a projection and keep the draft across company views at ${width}px`, async ({ page, baseURL }) => {
    await page.setViewportSize({ width, height: 900 })
    const { unmocked } = await answerFromTheMocks(page, new URL(baseURL!).origin, {
      'GET /api/companies': () => [],
      'GET /api/companies/NKE': () => ({
        ...LOADED, ticker: 'NKE', name: 'Example Company', jobs: [], gaps: { groups: [] }, waiting: [], year_end_changes: [],
      }),
      'GET /api/companies/NKE/layout': () => ({ company: 'NKE', tabs: [], panels: [], hidden: [], defaults: [] }),
      'GET /api/companies/NKE/quarter-update': () => NO_UPDATE,
      'GET /api/companies/NKE/research': () => NO_RESEARCH,
      'GET /api/runs': () => ({ runs: [], more: 0 }),
      'GET /api/companies/NKE/projection': () => projection({
        lens: 'growth', rationale: 'The model assumes steady sales growth.\n\nContradicts the lens: Store openings slowed.',
        nodes: projection().nodes.map((node) => node.name === 'growth' ? { ...node, basis: 'Current store openings support this assumption.' } : node),
      }),
      'GET /api/companies/NKE/projection/tracking': () => tracking([tracked('growth')]),
      'GET /api/companies/NKE/verdict': noVerdict,
      'GET /api/companies/NKE/thread': () => thread([group(message(1, 'How sustainable is growth?', 'done',
        '**Sales.** New stores contributed most of the growth.\n\n**Margins.** Higher costs offset pricing gains.\n\n- Watch new store sales\n- Check inventory',
      ))]),
    })
    await page.goto('/companies/NKE/projection')
    await page.getByRole('button', { name: 'Ask', exact: true }).click()
    const assistant = page.getByRole('complementary', { name: 'Research assistant' })
    const draft = assistant.getByRole('textbox', { name: /Ask a new/ })
    await expect(draft).toBeInViewport({ ratio: 1 })
    await page.evaluate(() => document.fonts.ready)
    if (width <= 760) {
      expect(await assistant.boundingBox()).toEqual({ x: 0, y: 0, width, height: 900 })
      await expect(page.getByRole('main')).toHaveCount(0)
      await expect(assistant.getByRole('button', { name: 'Expand assistant' })).toHaveCount(0)
    } else {
      const centers = await assistant.locator('header > svg, header > h2, header > span, header button:visible svg').evaluateAll(
        (elements) => elements.map((element) => {
          const { top, height } = element.getBoundingClientRect()
          return top + height / 2
        }),
      )
      expect(centers.length).toBeGreaterThanOrEqual(4)
      expect(Math.max(...centers) - Math.min(...centers)).toBeLessThanOrEqual(1)
    }
    const send = assistant.getByRole('button', { name: 'Send', exact: true })
    await expect(send).toHaveAttribute('aria-disabled', 'true')
    await draft.fill('How does this compare with last year?')
    const field = (await draft.boundingBox())!
    const arrow = (await send.boundingBox())!
    expect(Math.abs(field.y + field.height / 2 - arrow.y - arrow.height / 2)).toBeLessThanOrEqual(1)
    await expect(assistant.getByText('How sustainable is growth?')).toBeVisible()
    await expect(assistant.locator('strong').first()).toHaveText('Sales.')
    await expect(assistant.locator('ul li').getByText('Check inventory')).toBeVisible()
    expect(await sidewaysScroll(page)).toBe(0)
    const before = (await draft.boundingBox())!.y
    await assistant.getByRole('button', { name: 'Search questions' }).click()
    await expect(assistant.getByRole('searchbox')).toBeFocused()
    if (width <= 760) {
      await page.setViewportSize({ width: 844, height: 393 })
      await expect(assistant.getByRole('searchbox')).toBeFocused()
      await expect(draft).toBeInViewport({ ratio: 1 })
      await page.setViewportSize({ width, height: 900 })
    }
    await page.keyboard.press('Escape')
    await expect(assistant.getByRole('searchbox')).toBeHidden()
    await assistant.getByRole('button', { name: 'Follow up', exact: true }).scrollIntoViewIfNeeded()
    expect((await draft.boundingBox())!.y).toBe(before)
    await assistant.getByRole('button', { name: 'Follow up', exact: true }).click()
    const followUp = assistant.getByRole('textbox', { name: /Ask a follow-up/ })
    await expect(followUp).toBeFocused()
    await followUp.fill('And next year?')
    if (width <= 760) {
      await page.setViewportSize({ width, height: 390 })
      await expect(followUp).toBeInViewport({ ratio: 1 })
      await expect(assistant.getByRole('button', { name: 'Close assistant' })).toBeInViewport({ ratio: 1 })
      await page.setViewportSize({ width, height: 900 })
    }
    if (width > 1000) {
      await page.getByRole('link', { name: 'Questions', exact: true }).click()
      await expect(assistant).toBeHidden()
      await page.getByRole('link', { name: 'Projection', exact: true }).last().click()
      await expect(followUp).toHaveValue('And next year?')
    }
    await assistant.getByRole('button', { name: 'Cancel follow-up' }).click()
    await expect(draft).toHaveValue('How does this compare with last year?')
    if (width <= 760) {
      await assistant.getByRole('button', { name: /NKE Company/ }).click()
      await page.getByRole('button', { name: 'Projection', exact: true }).click()
      await expect(assistant.getByPlaceholder('Ask about the NKE projection…')).toHaveValue('')
      await assistant.getByRole('button', { name: /NKE Projection/ }).click()
      await page.getByRole('button', { name: 'Actions', exact: true }).click()
    } else {
      await assistant.getByText('Actions', { exact: true }).click()
    }
    await expect(assistant.getByRole('button', { name: 'Start research' })).toBeVisible()
    await expect(assistant.getByRole('button', { name: 'Propose again' })).toBeVisible()
    if (width <= 760) {
      await assistant.getByRole('button', { name: /NKE Actions/ }).click()
      await page.getByRole('button', { name: 'Company', exact: true }).click()
    } else {
      await assistant.getByText('Ask', { exact: true }).click()
    }
    await expect(draft).toHaveValue('How does this compare with last year?')
    if (width > 1000) {
      await page.getByRole('button', { name: 'Bear', exact: true }).click()
      await expect(page.getByRole('radio', { name: 'Bear' })).toBeHidden()
      await page.getByRole('link', { name: 'Projection', exact: true }).last().click()
      await expect(page.getByRole('button', { name: 'Bear', exact: true })).toHaveAttribute('aria-pressed', 'true')
      const table = page.getByRole('table', { name: 'The three cases' })
      const bounds = (await table.boundingBox())!
      expect(bounds.x + bounds.width).toBeLessThanOrEqual((await assistant.boundingBox())!.x)
      await page.getByRole('link', { name: 'Research', exact: true }).click()
      await expect(draft).toHaveValue('How does this compare with last year?')
    }
    await assistant.getByRole('button', { name: 'Close assistant' }).click()
    await expect(assistant).toBeHidden()
    await page.getByRole('button', { name: 'Ask', exact: true }).click()
    await expect(draft).toHaveValue('How does this compare with last year?')
    expect(unmocked).toEqual([])
  })
}
