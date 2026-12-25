import type { Projection, ProjectionCase } from '../../api/projections.ts'

export type ProjectionRow = {
  name: string
  label: string
  unit: string
  depth: number
  computed: boolean
  formula: string | null
  inputs: { name: string; label: string }[]
  /** The base year, then each projected year. */
  values: (number | null)[]
}

/** The indent stops growing here, so that a label still fits a phone; it also bounds the walk through loops. */
const DEEPEST = 4

/**
 * The longest chain of inputs from a figure that visits none twice: `prior()` lets a formula read its own figure,
 * directly or through others.
 */
function depthOf(name: string, inputs: Map<string, string[]>, path: Set<string> = new Set()): number {
  const read = inputs.get(name) ?? []
  if (read.length === 0) return 0
  let deepest = 1
  path.add(name)
  for (const input of read) {
    if (deepest === DEEPEST) break
    if (!path.has(input)) deepest = Math.max(deepest, Math.min(DEEPEST, 1 + depthOf(input, inputs, path)))
  }
  path.delete(name)
  return deepest
}

/** The tree's figures in the service's order, then the derived ones, then the two that each case has once. */
export function projectionRows(projection: Projection, shown: ProjectionCase): ProjectionRow[] {
  const { nodes, derived, base_year, fiscal_years } = projection
  const inputs = new Map(nodes.map((node) => [node.name, node.inputs]))
  const labels = new Map(nodes.map((node) => [node.name, node.label]))
  const years = new Map(shown.years.map((year) => [year.fiscal_year, year.figures]))

  const yearly = (name: string) => [
    base_year[name] ?? null,
    ...fiscal_years.map((fiscal_year) => years.get(fiscal_year)?.[name] ?? null),
  ]
  const lastYearOnly = (value: number | null) => [null, ...fiscal_years.slice(1).map(() => null), value]
  const calculated = (name: string, label: string, unit: string, values: (number | null)[]) => ({
    name,
    label,
    unit,
    depth: 0,
    computed: true,
    formula: null,
    inputs: [],
    values,
  })

  return [
    ...nodes.map((node) => ({
      name: node.name,
      label: node.label,
      unit: node.unit,
      depth: depthOf(node.name, inputs),
      computed: node.kind === 'computed',
      formula: node.formula,
      inputs: node.inputs.map((name) => ({ name, label: labels.get(name) ?? name })),
      values: yearly(node.name),
    })),
    ...derived.map(({ name, label, unit }) => calculated(name, label, unit, yearly(name))),
    calculated('share_price', 'Share price', 'USD per share', lastYearOnly(shown.share_price)),
    calculated('yearly_return_pct', 'Yearly return', 'percent', lastYearOnly(shown.yearly_return_pct)),
  ]
}
