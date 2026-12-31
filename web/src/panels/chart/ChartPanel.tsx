import { Table2 } from 'lucide-react'
import { useContext, type ReactNode } from 'react'
import { createPortal } from 'react-dom'

import { IconButton } from '../../ui/Button.tsx'
import { ChartFrame } from '../../ui/ChartFrame.tsx'
import { Dialog } from '../../ui/Dialog.tsx'
import { SeriesTable } from '../frame/SeriesTable.tsx'
import { notesFor, PanelNotes, TableNotes } from '../frame/PanelNotes.tsx'
import type { PanelProps } from '../registry.ts'
import { ChartDialogs } from './chartDialogs.ts'
import { Inspect } from './Inspect.tsx'
import { useIsPhone } from '../../ui/useIsPhone.ts'
import { PhoneLegend } from './PhoneLegend.tsx'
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
  const phone = useIsPhone()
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
  const { actions } = useContext(ChartDialogs)
  const controls = (
    <>
      {notes && <PanelNotes compact title={data.title} notes={notes} />}
      {canToggle && (
        <IconButton
          icon={Table2}
          label={showTable ? 'Hide table' : 'Data table'}
          aria-expanded={showTable}
          pressed={showTable}
          onClick={chart.toggleTable}
        />
      )}
    </>
  )
  return (
    <>
      {!enlarged && actions !== undefined ? actions && createPortal(controls, actions) : (
        <div className="flex justify-end gap-2">{controls}</div>
      )}
      {phone ? (
        <Inspect
          title={data.title}
          chart={chart}
          frame={(plot, period, visible) => (
            <ChartFrame
              compact
              enlarged={enlarged}
              legend={<PhoneLegend chart={chart} view={view} period={period} inspecting={visible} />}
            >
              <ChartWindow view={view}>{plot}</ChartWindow>
            </ChartFrame>
          )}
        >
          <PlotArea periods={chart.shown.periods} drawn={chart.drawn} stacked={stacked} compact />
        </Inspect>
      ) : (
        <ChartFrame
          enlarged={enlarged}
          tableOpen={showTable}
          legend={<Legend entries={chart.legend} onToggle={chart.toggle} onShowAll={chart.showAll} />}
        >
          <ChartWindow view={view}>
            <Inspect title={data.title} chart={chart}>
              <PlotArea periods={chart.shown.periods} drawn={chart.drawn} stacked={stacked} />
            </Inspect>
          </ChartWindow>
        </ChartFrame>
      )}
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
