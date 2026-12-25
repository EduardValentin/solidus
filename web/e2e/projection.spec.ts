import { expect, test } from '@playwright/test'

import { projection, tracked, tracking, valuedCase } from '../src/features/projection/testing.ts'
import { answerFromTheMocks, tabTo } from './support.ts'

const edited = projection({
  cases: [valuedCase('bull'), { ...valuedCase('base'), yearly_return_pct: 6.2 }, valuedCase('bear')],
})

test('open a stored projection and change an assumption by keyboard', async ({ page, baseURL }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  let stored = projection()
  const { elsewhere, unmocked } = await answerFromTheMocks(page, new URL(baseURL!).origin, {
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
  expect(await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)).toBe(0)
  expect(elsewhere, 'requests to another origin').toEqual([])
  expect(unmocked, 'api calls without a mock').toEqual([])
})
