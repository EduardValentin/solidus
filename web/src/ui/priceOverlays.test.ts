import { expect, it } from 'vitest'

import { overlayLines } from './priceOverlays.ts'

const days = ['2025-03-28', '2025-03-31', '2025-04-01', '2025-04-02']
const annual = { label: 'Income', unit: 'USD', points: [{ period_end: '2024-12-31', value: 10 }] }

it('carries the last known fiscal value into the window and steps on the first trading day after a weekend', () => {
  const quarterly = { ...annual, points: [...annual.points, { period_end: '2025-03-30', value: 20 }] }
  const { paths, axis } = overlayLines([annual, quarterly], days, 0, 3)
  expect(axis).toMatchObject({ unit: 'USD', top: 21, span: 12 })
  expect(paths[0].visible[0].at).toBe(0)
  expect(paths[1].visible[1].at).toBe(1)
  expect(paths[1].path).toContain('V')
  expect(paths[0].path).toMatch(/H1000$/)
})

it('does not draw future data or carry through an explicitly missing value', () => {
  const points = [...annual.points, { period_end: days[1], value: null }, { period_end: days[3], value: 40 }]
  const { paths } = overlayLines([{ ...annual, points }], days, 0, 2)
  expect(paths[0].path).toMatch(/H500$/)
  expect(overlayLines([{ ...annual, points }], days, 1, 2).paths[0].path).toBe('')
})

it('refits the shared axis without changing the remaining series mark', () => {
  const high = { ...annual, label: 'Sales', points: [{ period_end: days[0], value: 1000 }] }
  const both = overlayLines([high, annual], days, 0, 3)
  const solo = overlayLines([high, annual], days, 0, 3, ['Sales'])

  expect(solo.axis).toEqual(overlayLines([annual], days, 0, 3).axis)
  expect(solo.paths[1].color).toBe(both.paths[1].color)
})
