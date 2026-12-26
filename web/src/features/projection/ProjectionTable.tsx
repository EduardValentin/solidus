import { Link, useLocation } from 'react-router'

import type { CaseName, Projection } from '../../api/projections.ts'
import { DataTable } from '../../ui/DataTable.tsx'
import { formatFigure, rowUnitWords } from '../../ui/format.ts'
import { State } from '../../ui/State.tsx'
import { AssumptionCell } from './AssumptionCell.tsx'
import { projectionRows, type ProjectionRow } from './rows.ts'

const INDENTS = ['', 'pl-2', 'pl-4', 'pl-6', 'pl-8']
const NOTE = 'text-caption text-secondary'

const rowId = (name: string) => `row-${name}`

export function ProjectionTable({ projection, case: shown }: { projection: Projection; case: CaseName }) {
  const found = projection.cases.find((each) => each.case === shown)
  if (!found?.valued) return <State kind="unavailable">The {shown} case has no values yet.</State>

  const years = [projection.base_fiscal_year, ...projection.fiscal_years]
  const title = `${shown[0].toUpperCase()}${shown.slice(1)} case projection`

  return (
    <DataTable
      caption={title}
      unit="Figure"
      columns={years.map((year) => ({ key: String(year), label: `FY${year}` }))}
      rows={projectionRows(projection, found).map((row) => ({
        key: row.name,
        label: <RowLabel row={row} />,
        values: row.values.map((value, column) => {
          // The base year is reported, so only a projected year of an assumption is edited.
          const assumed = column === 0 || row.computed ? undefined : found.values[row.name]?.[column - 1]
          return assumed === undefined ? (
            formatFigure(value, row.unit)
          ) : (
            <AssumptionCell
              key={`${shown}-${row.name}-${years[column]}`}
              ticker={projection.company}
              case={shown}
              node={row.name}
              label={row.label}
              unit={row.unit}
              fiscalYear={years[column]}
              value={assumed}
            />
          )
        }),
      }))}
    />
  )
}

function RowLabel({ row }: { row: ProjectionRow }) {
  const { pathname, search } = useLocation()

  return (
    <div id={rowId(row.name)} tabIndex={-1} className={`font-normal wrap-anywhere ${INDENTS[row.depth]}`}>
      <div className="font-medium">{row.label}</div>
      <div className={NOTE}>{rowUnitWords(row.unit)}</div>
      {row.computed && <div className={NOTE}>Computed from other figures</div>}
      {row.formula !== null && (
        <>
          <div className={NOTE}>{row.formula}</div>
          <ul className="flex flex-wrap gap-x-2">
            {row.inputs.map((input) => (
              <li key={input.name}>
                {/* The <base> tag would send a bare "#row" to the home page, so the link keeps the current address. */}
                <Link
                  to={{ pathname, search, hash: `#${rowId(input.name)}` }}
                  replace
                  onClick={() => document.getElementById(rowId(input.name))?.focus()}
                  className="hit relative text-caption text-accent underline"
                >
                  {input.label}
                </Link>
              </li>
            ))}
          </ul>
        </>
      )}
    </div>
  )
}
