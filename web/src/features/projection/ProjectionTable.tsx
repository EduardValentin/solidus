import { Equation } from '../../explanations/Equation.tsx'
import { Info } from 'lucide-react'
import { useRef, useState } from 'react'
import { useLocation } from 'react-router'

import type { CaseName, Projection } from '../../api/projections.ts'
import { IconButton } from '../../ui/Button.tsx'
import { DataTable } from '../../ui/DataTable.tsx'
import { Dialog } from '../../ui/Dialog.tsx'
import { formatFigure, rowUnitWords, sentence } from '../../ui/format.ts'
import { State } from '../../ui/State.tsx'
import { Text, TextLink } from '../../ui/Text.tsx'
import { WordButton } from '../../ui/WordButton.tsx'
import { AssumptionCell } from './AssumptionCell.tsx'
import { projectionRows, type ProjectionRow } from './rows.ts'

const INDENTS = ['', 'pl-2', 'pl-4', 'pl-6', 'pl-8']

const rowId = (name: string) => `row-${name}`

/** Whether a figure of the unit reads as one on its own, as a percentage does and a count of millions does not. */
const saysItsUnit = (unit: string) => /[^\d.,]/.test(formatFigure(1, unit))

type Props = {
  projection: Projection
  case: CaseName
  /** Asks the agent about one row, in one year or in all of them, and returns the focus to `from` afterwards. */
  onAsk?: (node: string, fiscalYear: number | undefined, from: HTMLElement | null) => void
}

export function ProjectionTable({ projection, case: shown, onAsk }: Props) {
  const found = projection.cases.find((each) => each.case === shown)
  if (!found?.valued) return <State kind="unavailable">The {shown} case has no values yet.</State>

  const years = [projection.base_fiscal_year, ...projection.fiscal_years]
  const title = `${sentence(shown)} case projection`

  return (
    <DataTable
      caption={title}
      unit="Figure"
      columns={years.map((year) => ({ key: String(year), label: `FY${year}` }))}
      rows={projectionRows(projection, found).map((row) => ({
        key: row.name,
        label: <RowLabel row={row} onAsk={onAsk && ((from) => onAsk(row.name, undefined, from))} />,
        info: (row.computed || row.formula !== null) && <RowExplanation row={row} />,
        values: Object.fromEntries(
          row.values.map((value, column) => {
            // The base year is reported, so only a projected year of an assumption is edited.
            const assumed = column === 0 || row.computed ? undefined : found.values[row.name]?.[column - 1]
            const ask = column === 0 || !onAsk
              ? undefined
              : (from: HTMLElement | null) => onAsk(row.name, years[column], from)
            return [
              years[column],
              assumed === undefined ? (
                ask && value !== null ? (
                  <WordButton
                    aria-label={`${row.label}, FY${years[column]}: ${formatFigure(value, row.unit)}, ask the agent`}
                    onClick={(event) => ask(event.currentTarget)}
                    onContextMenu={(event) => {
                      event.preventDefault()
                      ask(event.currentTarget)
                    }}
                  >
                    {formatFigure(value, row.unit)}
                  </WordButton>
                ) : formatFigure(value, row.unit)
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
                  onAsk={ask}
                />
              ),
            ]
          }),
        ),
      }))}
    />
  )
}

function RowLabel({ row, onAsk }: { row: ProjectionRow; onAsk?: (from: HTMLElement) => void }) {
  return (
    <div
      id={rowId(row.name)}
      tabIndex={-1}
      onFocus={(event) => event.currentTarget.scrollIntoView?.({ block: 'nearest' })}
      className={`font-normal wrap-anywhere ${INDENTS[row.depth]}`}
    >
      {onAsk ? (
        <WordButton
          aria-label={`${row.label}: ask the agent`}
          onClick={(event) => onAsk(event.currentTarget)}
          onContextMenu={(event) => {
            event.preventDefault()
            onAsk(event.currentTarget)
          }}
        >
          {row.label}
        </WordButton>
      ) : (
        <div className="font-medium">{row.label}</div>
      )}
      {!saysItsUnit(row.unit) && (
        <Text kind="note" as="p">
          {rowUnitWords(row.unit)}
        </Text>
      )}
    </div>
  )
}

/** How a row's figures are had: their unit, the formula and the rows it reads. */
function RowExplanation({ row }: { row: ProjectionRow }) {
  const { pathname, search } = useLocation()
  const [open, setOpen] = useState(false)
  // The input row chosen in the dialog takes the focus as the dialog closes.
  const chosen = useRef<HTMLElement | null>(null)

  return (
    <>
      <IconButton
        icon={Info}
        label={`Explain ${row.label}`}
        aria-haspopup="dialog"
        onClick={() => {
          chosen.current = null
          setOpen(true)
        }}
      />
      <Dialog open={open} title={row.label} onClose={() => setOpen(false)} finalFocus={() => chosen.current ?? true}>
        <div className="grid justify-items-start gap-2 text-control wrap-anywhere">
          <p className="text-secondary">{rowUnitWords(row.unit)}</p>
          {row.computed && <p>Calculated</p>}
          {row.formula !== null && (
            <>
              <Equation text={row.formula} />
              <ul className="flex flex-wrap gap-x-4">
                {row.inputs.map((input) => (
                  <li key={input.name}>
                    {/* The <base> tag would send a bare "#row" to the home page, so the link keeps the address. */}
                    <TextLink
                      to={{ pathname, search, hash: `#${rowId(input.name)}` }}
                      replace
                      onClick={() => {
                        chosen.current = document.getElementById(rowId(input.name))
                        setOpen(false)
                      }}
                    >
                      {input.label}
                    </TextLink>
                  </li>
                ))}
              </ul>
            </>
          )}
        </div>
      </Dialog>
    </>
  )
}
