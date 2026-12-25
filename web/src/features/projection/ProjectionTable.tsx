import { Link, useLocation } from 'react-router'

import type { CaseName, Projection } from '../../api/projections.ts'
import { CELL, NEWEST, ROW_HEADING, ScrollRegion } from '../../panels/frame/tableParts.tsx'
import { formatFigure, rowUnitWords } from '../../ui/format.ts'
import { linkStyle } from '../../ui/linkStyle.ts'
import { AssumptionCell } from './AssumptionCell.tsx'
import { projectionRows, type ProjectionRow } from './rows.ts'

const INDENTS = ['', 'pl-8', 'pl-16', 'pl-24', 'pl-32']
const NOTE = 'mt-4 text-size-caption font-body text-muted'

const rowId = (name: string) => `row-${name}`

export function ProjectionTable({ projection, case: shown }: { projection: Projection; case: CaseName }) {
  const found = projection.cases.find((each) => each.case === shown)
  if (!found?.valued) return <p className="text-muted">The {shown} case has no values yet.</p>

  const years = [projection.base_fiscal_year, ...projection.fiscal_years]
  const title = `${shown[0].toUpperCase()}${shown.slice(1)} case projection`

  return (
    <ScrollRegion label={title}>
      <thead className="text-muted">
        <tr>
          <th scope="col" className={ROW_HEADING}>
            Figure
          </th>
          {years.map((year, column) => (
            <th key={year} scope="col" className={`${CELL} font-label ${column === 0 ? NEWEST : ''}`}>
              FY{year}
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {projectionRows(projection, found).map((row) => (
          <tr key={row.name}>
            <th scope="row" id={rowId(row.name)} tabIndex={-1} className={ROW_HEADING}>
              <RowLabel row={row} />
            </th>
            {row.values.map((value, column) => {
              // The base year is reported, so only a projected year of an assumption is edited.
              const assumed = column === 0 || row.computed ? undefined : found.values[row.name]?.[column - 1]
              return (
                <td key={years[column]} className={`${CELL} ${column === 0 ? NEWEST : ''}`}>
                  {assumed === undefined ? (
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
                  )}
                </td>
              )
            })}
          </tr>
        ))}
      </tbody>
    </ScrollRegion>
  )
}

function RowLabel({ row }: { row: ProjectionRow }) {
  const { pathname, search } = useLocation()

  return (
    <div className={`max-tablet:max-w-tree-label ${INDENTS[row.depth]}`}>
      <div>{row.label}</div>
      <div className={NOTE}>{rowUnitWords(row.unit)}</div>
      {row.computed && <div className={NOTE}>Computed from other figures</div>}
      {row.formula !== null && (
        <>
          <div className={NOTE}>{row.formula}</div>
          <ul className="m-0 flex list-none flex-wrap gap-9 p-0">
            {row.inputs.map((input) => (
              <li key={input.name}>
                {/* The <base> tag would send a bare "#row" to the home page, so the link keeps the current address. */}
                <Link
                  to={{ pathname, search, hash: `#${rowId(input.name)}` }}
                  replace
                  onClick={() => document.getElementById(rowId(input.name))?.focus()}
                  className={`${linkStyle} text-size-caption`}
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
