import { ScanSearch } from 'lucide-react'
import { useState, type ReactNode } from 'react'

import { Button } from '../../ui/Button.tsx'
import { ChartFrame } from '../../ui/ChartFrame.tsx'
import { Dialog } from '../../ui/Dialog.tsx'
import { SeriesTable } from '../frame/SeriesTable.tsx'
import { MissingSeries } from '../frame/MissingSeries.tsx'
import type { PanelProps } from '../registry.ts'
import { Inspect } from './Inspect.tsx'
import { Legend } from './Legend.tsx'
import { notDrawn } from './notDrawn.ts'
import { PlotArea } from './Plot.tsx'
import { RangeControl } from './RangeControl.tsx'
import type { Chart } from './useChart.ts'

type Props = PanelProps & {
  chart: Chart
  beside?: ReactNode
  table?: ReactNode
}

export function ChartPanel(props: Props) {
  const { data, level, larger, rowActions, rowMarkers, chart, beside, table } = props
  const allData = level === 'all_data'
  return (
    <>
      {chart.legend.length > 0 && (
        <>
          <ChartView {...props} />
          {larger && (
            <Dialog open wide title={data.title} onClose={larger.onClose}>
              <ChartView {...props} enlarged />
              <MissingSeries series={data.series} notes={notDrawn(chart.shown)} />
            </Dialog>
          )}
        </>
      )}
      {beside}
      <MissingSeries series={data.series} notes={allData ? [] : notDrawn(chart.shown)} />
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

function ChartView({ chart, data, stacked, enlarged, rowActions, rowMarkers }: Props & { enlarged?: boolean }) {
  const [inspecting, setInspecting] = useState(false)
  const caption = data.title + ', exact values'
  return (
    <>
      <ChartFrame
        enlarged={enlarged}
        legend={<Legend entries={chart.legend} onToggle={chart.toggle} onShowAll={chart.showAll} />}
        range={data.periods.length > 0 && <RangeControl periods={data.periods} chart={chart} />}
        inspection={
          <Button icon={ScanSearch} variant="plain" onClick={() => setInspecting(true)} aria-haspopup="dialog">
            Inspect
          </Button>
        }
      >
        <Inspect title={data.title} chart={chart}>
          <PlotArea periods={chart.shown.periods} drawn={chart.drawn} stacked={stacked} />
        </Inspect>
      </ChartFrame>
      {inspecting && (
        <Dialog open wide title={caption} onClose={() => setInspecting(false)}>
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
