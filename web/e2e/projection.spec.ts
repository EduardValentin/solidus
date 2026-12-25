import { expect, test } from '@playwright/test'

import { projection, tracked, tracking, valuedCase } from '../src/features/projection/testing.ts'
import { answerFromTheMocks, sidewaysScroll, tabTo } from './support.ts'

const edited = projection({
  cases: [valuedCase('bull'), { ...valuedCase('base'), yearly_return_pct: 6.2 }, valuedCase('bear')],
})

test('open a stored projection and change an assumption by keyboard', async ({ page, baseURL }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  let stored = projection()
  const { elsewhere, unmocked } = await answerFromTheMocks(page, new URL(baseURL!).origin, {
    'GET /api/runs': () => ({ runs: [], more: 0 }),
    'GET /api/companies/NKE/projection': () => stored,
    'GET /api/companies/NKE/projection/tracking': () => tracking([tracked('growth')]),
    'PUT /api/companies/NKE/projection/cases/base/values': () => (stored = edited),
  })

  await page.goto('/companies/NKE/projection')
  await expect(page.getByRole('heading', { level: 1, name: 'NKE projection' })).toBeFocused()
  const summary = page.locator('section', { has: page.getByRole('heading', { name: 'Annual return' }) })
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

  const table = page.getByRole('region', { name: 'Base case projection' })
  expect(await table.evaluate((region) => region.scrollLeft), 'the years have scrolled').toBeGreaterThan(0)
  const labels = (await page.getByRole('rowheader', { name: /^Growth/ }).first().boundingBox())!
  expect(labels.x, 'the labels stay in view').toBeGreaterThanOrEqual((await table.boundingBox())!.x)
  for (const year of ['FY2030', 'FY2029', 'FY2028', 'FY2027']) {
    await page.keyboard.press('Shift+Tab')
    const focused = page.getByRole('button', { name: `Growth, ${year}` })
    await expect(focused).toBeFocused()
    expect((await focused.boundingBox())!.x, `${year} is clear of the labels`).toBeGreaterThanOrEqual(
      labels.x + labels.width,
    )
  }
  expect(elsewhere, 'requests to another origin').toEqual([])
  expect(unmocked, 'api calls without a mock').toEqual([])
})
