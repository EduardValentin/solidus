import { ScanSearch } from 'lucide-react'
import { useContext, useState, type ComponentType, type ReactNode } from 'react'

import { Button } from '../../ui/Button.tsx'
import { ChartFrame } from '../../ui/ChartFrame.tsx'
import { Dialog } from '../../ui/Dialog.tsx'
import { SeriesTable } from '../frame/SeriesTable.tsx'
import { notesFor, PanelNotes, TableNotes } from '../frame/PanelNotes.tsx'
import type { PanelProps } from '../registry.ts'
import { ChartDialogs } from './chartDialogs.ts'
import { Inspect } from './Inspect.tsx'
import { Legend } from './Legend.tsx'
import { PlotArea, type PlotProps } from './Plot.tsx'
import { RangeControl } from './RangeControl.tsx'
import type { Chart } from './useChart.ts'

type Props = PanelProps & {
  chart: Chart
  beside?: ReactNode
  table?: ReactNode
  /** What draws the marks; bars, lines and diamonds on two axes unless the chart brings its own. */
  plot?: ComponentType<PlotProps>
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
            <Dialog open wide title={data.title} onClose={larger.onClose}>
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

function ChartView({
  chart,
  data,
  stacked,
  enlarged,
  rowActions,
  rowMarkers,
  level,
  plot: Plot = PlotArea,
}: Props & { enlarged?: boolean }) {
  const [inspecting, setInspecting] = useState(false)
  const { inspection } = useContext(ChartDialogs)
  const notes = notesFor(data, enlarged ? 'trend' : level, chart)
  const fromMenu = !enlarged && typeof inspection === 'object' ? inspection : undefined
  const caption = data.title + ', exact values'
  return (
    <>
      <ChartFrame
        enlarged={enlarged}
        legend={<Legend entries={chart.legend} onToggle={chart.toggle} onShowAll={chart.showAll} />}
        range={data.periods.length > 0 && <RangeControl periods={data.periods} chart={chart} />}
        notes={notes && <PanelNotes title={data.title} notes={notes} />}
        inspection={
          (!inspection || enlarged || !notes) && (
            <Button size="compact" icon={ScanSearch} variant="plain" onClick={() => setInspecting(true)} aria-haspopup="dialog">
              Inspect
            </Button>
          )
        }
      >
        <Inspect title={data.title} chart={chart}>
          <Plot periods={chart.shown.periods} drawn={chart.drawn} stacked={stacked} />
        </Inspect>
      </ChartFrame>
      {(inspecting || fromMenu) && (
        <Dialog open wide title={caption} onClose={fromMenu?.onClose ?? (() => setInspecting(false))}>
          <SeriesTable
            title={caption}
            data={{ ...data, ...chart.shown }}
            rowActions={rowActions}
            rowMarkers={rowMarkers}
          />
        </Dialog>
      )}
    </>
  )
}
