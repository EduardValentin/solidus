import { useId } from 'react'

import { Legend as SeriesLegend, type ChartSeries } from '../../ui/ChartFrame.tsx'
import type { LegendEntry } from './drawn.ts'
import { SHAPES } from './shapes.tsx'

type Props = {
  values?: ReadonlyMap<string, string>
  entries: LegendEntry[]
  onToggle: (seriesKey: string) => void
  onShowAll: () => void
}

export function Legend({ entries, onToggle, onShowAll, values }: Props) {
  const hidden = entries.filter((entry) => !entry.on).map((entry) => entry.seriesKey)
  return (
    <SeriesLegend
      values={values}
      series={entries.map((entry) => ({
        ...chartSeries(entry),
        label: (values ? entry.label : withUnit(entry))
          .replace(' growth against the prior year', ' growth')
          .replace('Earnings per diluted share growth', 'Diluted EPS growth'),
        fullLabel: values ? undefined : withUnit(entry),
      }))}
      hidden={hidden}
      onChange={(next) => {
        if (!next.length) return onShowAll()
        const changed = entries.find((entry) => entry.on === next.includes(entry.seriesKey))
        if (changed) onToggle(changed.seriesKey)
      }}
    />
  )
}

export function chartSeries(entry: LegendEntry): ChartSeries {
  return { key: entry.seriesKey, label: entry.label, swatch: <Swatch entry={entry} /> }
}

const withUnit = ({ label, scale }: LegendEntry) => (scale.unit ? `${label} (${scale.unit})` : label)

/** The mark of a series, emptied to its outline while the series is off. */
export function Swatch({ entry }: { entry: LegendEntry }) {
  const hatches = useId()
  return SHAPES[entry.shape].swatch(entry, { on: entry.on, hatches })
}
