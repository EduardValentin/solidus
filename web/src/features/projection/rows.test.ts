import { describe, expect, it } from 'vitest'

import { projectionRows } from './rows.ts'
import { projection } from './testing.ts'

const answer = projection()
const base = answer.cases[1]

type Node = (typeof answer.nodes)[number]

const made = (name: string, inputs: string[]): Node => ({
  ...answer.nodes[2],
  name,
  label: name,
  kind: inputs.length ? 'computed' : 'assumption',
  formula: inputs.length ? inputs.join(' + ') : null,
  inputs,
})

const depths = (...nodes: Node[]) =>
  Object.fromEntries(
    projectionRows(projection({ nodes, derived: [] }), base)
      .slice(0, nodes.length)
      .map((row) => [row.name, row.depth]),
  )

describe('projectionRows', () => {
  it('orders rows as the service returns them', () => {
    expect(projectionRows(answer, base).slice(0, 4).map((row) => row.name)).toEqual([
      'gross_profit',
      'revenue',
      'growth',
      'gross_margin',
    ])
  })

  it('indents a computed row by its depth', () => {
    const rows = projectionRows(answer, base)

    expect(rows.slice(0, 4).map((row) => row.depth)).toEqual([2, 1, 0, 0])
  })

  it('ends on a formula that reads its own prior year', () => {
    expect(depths(made('sales', ['sales']))).toEqual({ sales: 1 })
  })

  it('counts a loop of two without walking it twice', () => {
    expect(depths(made('a', ['b', 'x']), made('b', ['a', 'y']), made('x', []), made('y', []))).toEqual({
      a: 2,
      b: 2,
      x: 0,
      y: 0,
    })
  })

  it('stays quick and caps the indent when every figure reads every other', () => {
    const names = Array.from({ length: 60 }, (_, index) => `n${index}`)

    const found = depths(...names.map((name) => made(name, names)))

    expect(new Set(Object.values(found))).toEqual(new Set([4]))
  })

  it('adds derived figures and the two case figures last', () => {
    const rows = projectionRows(answer, base)

    expect(rows.slice(4).map((row) => row.name)).toEqual(['eps', 'share_price', 'yearly_return_pct'])
    expect(rows.slice(4).every((row) => row.computed && row.formula === null)).toBe(true)
  })

  it('holds the base year and the five projected years', () => {
    const [grossProfit, , growth, , eps, price, yearly] = projectionRows(answer, base)

    expect(grossProfit.values).toHaveLength(6)
    expect(grossProfit.values[0]).toBe(19_911_000_000)
    expect(growth.values).toEqual([null, 3, 3, 3, 2, 2])
    expect(eps.values[0]).toBeNull()
    expect(price.values).toEqual([null, null, null, null, null, 100])
    expect(yearly.values).toEqual([null, null, null, null, null, 8.4])
  })

  it('names the rows a computed figure reads by their labels', () => {
    expect(projectionRows(answer, base)[0].inputs).toEqual([
      { name: 'revenue', label: 'Revenue' },
      { name: 'gross_margin', label: 'Gross margin' },
    ])
  })
})
