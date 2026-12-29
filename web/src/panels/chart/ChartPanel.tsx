import { Table2 } from 'lucide-react'
import { useContext, type ReactNode } from 'react'

import { Button } from '../../ui/Button.tsx'
import { ChartFrame } from '../../ui/ChartFrame.tsx'
import { Dialog } from '../../ui/Dialog.tsx'
import { SeriesTable } from '../frame/SeriesTable.tsx'
import { notesFor, PanelNotes, TableNotes } from '../frame/PanelNotes.tsx'
import type { PanelProps } from '../registry.ts'
import { ChartDialogs } from './chartDialogs.ts'
import { Inspect } from './Inspect.tsx'
import { Legend } from './Legend.tsx'
import { PlotArea } from './Plot.tsx'
import { ChartWindow, type Navigation } from '../../ui/ChartWindow.tsx'
import { DEFAULT_RANGE, periodsIn } from './chartRange.ts'
import type { Chart } from './useChart.ts'

type Props = PanelProps & {
  chart: Chart
  beside?: ReactNode
  table?: ReactNode
}

export function ChartPanel(props: Props) {
  const { data, level, rowActions, rowMarkers, chart, beside, table } = props
  const { larger } = useContext(ChartDialogs)
  const allData = level === 'all_data'
  return (
    <>
      {chart.legend.length > 0 && (
        <>
          <ChartView {...props} />
          {larger && (
            <Dialog open wide="screen" title={data.title} onClose={larger.onClose}>
              <ChartView {...props} enlarged />
            </Dialog>
          )}
        </>
      )}
      {beside}
      {!chart.legend.length && <TableNotes data={data} level={level} chart={chart} />}
      {allData &&
        (table ?? (
          <SeriesTable
            title={data.title + ', exact values'}
            data={data}
            rowActions={rowActions}
            rowMarkers={rowMarkers}
          />
        ))}
    </>
  )
}

function ChartView({ chart, data, stacked, enlarged, rowActions, rowMarkers, level }: Props & { enlarged?: boolean }) {
  const canToggle = enlarged || level !== 'all_data'
  const showTable = canToggle && chart.tableOpen
  const [start] = periodsIn(chart.range, data.periods, chart.perYear)
  const view: Navigation = {
    start,
    size: chart.shown.periods.length,
    count: data.periods.length,
    min: 1,
    reset: () => chart.chooseRange(DEFAULT_RANGE),
    change: ({ start, size }) =>
      chart.chooseRange(
        size === data.periods.length
          ? 'all'
          : {
              from: data.periods[start].label,
              to: data.periods[start + size - 1].label,
            },
      ),
  }
  const notes = notesFor(data, enlarged ? 'trend' : level, chart)
  const caption = data.title + ', exact values'
  return (
    <>
      <ChartFrame
        enlarged={enlarged}
        tableOpen={showTable}
        legend={<Legend entries={chart.legend} onToggle={chart.toggle} onShowAll={chart.showAll} />}
        notes={notes && <PanelNotes title={data.title} notes={notes} />}
        tableControl={
          canToggle && (
            <Button size="compact" icon={Table2} variant="plain" aria-expanded={showTable} onClick={chart.toggleTable}>
              {showTable ? 'Hide table' : 'Data table'}
            </Button>
          )
        }
      >
        <ChartWindow view={view}>
          <Inspect title={data.title} chart={chart}>
            <PlotArea periods={chart.shown.periods} drawn={chart.drawn} stacked={stacked} />
          </Inspect>
        </ChartWindow>
      </ChartFrame>
      {showTable && (
        <SeriesTable
          title={caption}
          data={{ ...data, ...chart.shown }}
          rowActions={rowActions}
          rowMarkers={rowMarkers}
        />
      )}
    </>
  )
}
