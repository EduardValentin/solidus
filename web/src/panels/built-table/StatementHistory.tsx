import { useState } from 'react'

import type { PanelSeries, TableData } from '../../api/panels.ts'
import { HistoryButton } from '../../ui/DataTable.tsx'
import { Text } from '../../ui/Text.tsx'
import { Dialog } from '../../ui/Dialog.tsx'
import { ChartWindow, type WindowBounds } from '../../ui/ChartWindow.tsx'
import { legendEntries } from '../chart/drawn.ts'
import { Inspect } from '../chart/Inspect.tsx'
import { barMark } from '../chart/marks.ts'
import { PlotArea } from '../chart/Plot.tsx'

type Row = TableData['rows'][number]

export function StatementHistory({ row, columns, notes = [] }: { row: Row; columns: string[]; notes?: string[] }) {
  const [open, setOpen] = useState(false)
  const title = row.cells[0].text
  if (!row.cells.some((cell) => cell.value !== null)) return title
  return (
    <>
      <HistoryButton title={title} onOpen={() => setOpen(true)} />
      {open && (
        <Dialog open wide title={title} onClose={() => setOpen(false)}>
          <HistoryPlot row={row} columns={columns} />
          {notes.length > 0 && (
            <Text as="ul" kind="note" className="mt-4">
              {notes.map((note) => <li key={note} className="mt-2">{note}</li>)}
            </Text>
          )}
        </Dialog>
      )}
    </>
  )
}

function HistoryPlot({ row, columns }: { row: Row; columns: string[] }) {
  const [bounds, change] = useState<WindowBounds>()
  const count = columns.length - 1
  const { start, size } = bounds && bounds.start + bounds.size <= count ? bounds : { start: 0, size: count }
  const visible = <T,>(items: T[]) => items.slice(1).reverse().slice(start, start + size)
  const periods = visible(columns).map((label) => {
    const [year, quarter] = label.split(' Q')
    return {
      label, fiscal_year: Number(year.slice(2)), fiscal_quarter: quarter ? Number(quarter) : null,
      period_end: null, after_transition: null,
    }
  })
  const title = row.cells[0].text
  const series: PanelSeries[] = [{
    key: 'statement', label: title, unit: row.cells.find((cell) => cell.unit)?.unit ?? null,
    figure: row.figure, axis: null, role: null, missing: null,
    points: row.cells.slice(1).reverse().map(({ value, text }) => ({
      value, text, status: value === null ? 'missing' : 'resolved',
    })),
  }]
  const slice = <T,>(items: T[]) => items.slice(start, start + size)
  const drawn = legendEntries(series, () => ({ shape: 'bar', side: 'left', mark: barMark(0) }), [], slice)
  const shown = { periods, series: series.map((item) => ({ ...item, points: slice(item.points) })) }
  return (
    <div className="h-80">
      <ChartWindow view={{ start, size, count, min: 1, change, reset: () => change(undefined) }}>
        <Inspect title={title} chart={{ drawn, shown }}>
          <PlotArea periods={periods} drawn={drawn} />
        </Inspect>
      </ChartWindow>
    </div>
  )
}
