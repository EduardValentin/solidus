import { useId } from 'react'

import { Legend as SeriesLegend, type ChartSeries } from '../../ui/ChartFrame.tsx'
import type { LegendEntry } from './drawn.ts'
import { Hatches, hatched } from './Hatches.tsx'
import { dashOf } from './marks.ts'

type Props = { entries: LegendEntry[]; onToggle: (seriesKey: string) => void; onShowAll: () => void }

export function Legend({ entries, onToggle, onShowAll }: Props) {
  const hidden = entries.filter((entry) => !entry.on).map((entry) => entry.seriesKey)
  return (
    <SeriesLegend
      series={entries.map((entry) => ({
        ...chartSeries(entry),
        label: withUnit(entry)
          .replace(' growth against the prior year', ' growth')
          .replace('Earnings per diluted share growth', 'Diluted EPS growth'),
        fullLabel: withUnit(entry),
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
  const id = useId()
  const { shape, mark, on } = entry
  const emptied = { fill: 'none', stroke: 'currentColor' }
  if (shape === 'line') {
    return (
      <svg aria-hidden="true" viewBox="0 0 18 10" className="w-5 shrink-0">
        {on ? (
          <path d="M0 5h18" stroke={mark.latest} strokeWidth={3} strokeDasharray={dashOf(mark)} />
        ) : (
          <rect x={0.5} y={3} width={17} height={4} {...emptied} />
        )}
      </svg>
    )
  }
  return (
    <svg aria-hidden="true" viewBox="0 0 10 10" className="w-3 shrink-0">
      <Hatches id={id} drawn={[entry]} />
      {shape === 'bar' ? (
        <rect x={0.5} y={0.5} width={9} height={9} rx={2} {...(on ? { fill: hatched(id, entry, true) } : emptied)} />
      ) : (
        <path d="M5 .7L9.3 5 5 9.3.7 5Z" {...(on ? { fill: mark.latest } : emptied)} />
      )}
    </svg>
  )
}
