import type { CaseName, Projection, ProjectionTracking } from '../../api/projections.ts'
import { formatFigure, rowUnitWords, sentence } from '../../ui/format.ts'
import type { Subject } from '../thread/passage.ts'
import { projectionRows, type ProjectionRow } from './rows.ts'

/** Room left of the message's 4,000 characters for the owner's own words. */
const LONGEST_CONTEXT = 3000

/** What the agent is told about the figures the owner asks about: one row of one case, in one year or all of them. */
export function askSubject(
  projection: Projection,
  shown: CaseName,
  name: string,
  fiscalYear?: number,
  tracking?: ProjectionTracking,
): Subject {
  const found = projection.cases.find((each) => each.case === shown)!
  const rows = projectionRows(projection, found)
  const row = rows.find((each) => each.name === name)!
  const years = [projection.base_fiscal_year, ...projection.fiscal_years]
  const assumed = (each: ProjectionRow) => !each.computed && each.name in found.values
  const basis = (node: string) => projection.nodes.find((each) => each.name === node)?.basis
  const figures = (each: ProjectionRow) =>
    projection.fiscal_years
      .filter((year) => fiscalYear === undefined || year === fiscalYear)
      .map((year) => `FY${year} ${formatFigure(each.values[years.indexOf(year)], each.unit)}`)
      .join(', ')
  const described = (each: ProjectionRow) =>
    `${each.label} (${each.name}, ${rowUnitWords(each.unit)}): ${figures(each)}`
  const caseTotal = name === 'share_price' || name === 'yearly_return_pct'
  const path = assumed(row)
    ? `cases.${shown}.values.${name}`
    : caseTotal ? `cases.${shown}.${name} (calculated)` : `cases.${shown}.years[].figures.${name} (calculated)`
  const tracked = tracking?.cases.find((each) => each.case === shown)?.assumptions.find((each) => each.node === name)

  const readers = rows.filter((each) => each.inputs.some((input) => input.name === name))
  const driving = new Set(row.inputs.map((input) => input.name))
  for (const input of driving) rows.find((each) => each.name === input)?.inputs.forEach((each) => driving.add(each.name))
  if (assumed(row)) readers.forEach((reader) => reader.inputs.forEach((input) => driving.add(input.name)))
  const related = rows.filter((each) => each.name !== name && driving.has(each.name) && assumed(each))

  const context = [
    `Company: ${projection.company}. Case: ${shown}. Lens: ${projection.lens ?? 'unset'}.`,
    `Projection updated: ${projection.changed_at}. State: ${projection.state}.`,
    'Check the evidence (reported figures, research, filings), cite source and period, and recommend whether to keep or change the figures.',
    'Do not change or settle anything until I explicitly confirm.',
    `KPI: ${described(row)}`,
    `Value path: ${path}`,
    row.values[0] != null && `Reported base FY${projection.base_fiscal_year}: ${formatFigure(row.values[0], row.unit)}`,
    row.formula && `Formula: ${name} = ${row.formula}`,
    basis(name) && `Saved basis: ${basis(name)}`,
    tracked?.completed &&
      `Tracking FY${tracked.completed.fiscal_year}: assumed ${formatFigure(tracked.completed.assumed, row.unit)}, ` +
        `reported ${formatFigure(tracked.completed.reported, row.unit)}`,
    ...readers.filter((each) => each.formula).map((each) => `Used by: ${each.name} = ${each.formula}`),
    ...related.map((each) => `Related assumption: ${described(each)}${basis(each.name) ? `. Basis: ${basis(each.name)}` : ''}`),
  ].filter((line): line is string => !!line)

  // The related assumptions come last, so they are what a long basis leaves out.
  while (context.join('\n').length > LONGEST_CONTEXT && context.at(-1)!.startsWith('Related')) context.pop()

  return {
    title: `${sentence(shown)} case · ${row.label} · ${
      fiscalYear === undefined ? `FY${projection.fiscal_years[0]}–FY${projection.fiscal_years.at(-1)}` : `FY${fiscalYear}`
    }`,
    context: context.join('\n').slice(0, LONGEST_CONTEXT),
  }
}
