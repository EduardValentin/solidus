import { SeriesTable } from '../frame/SeriesTable.tsx'
import { shownAt } from '../frame/levels.ts'
import { MissingSeries } from '../frame/MissingSeries.tsx'
import type { PanelProps } from '../registry.ts'

export function Table({ data, level, rowMarkers, rowActions }: PanelProps) {
  return (
    <>
      <SeriesTable
        title={level === 'all_data' ? `${data.title}, exact values` : data.title}
        data={shownAt(level, data)}
        rowMarkers={rowMarkers}
        rowActions={rowActions}
      />
      <MissingSeries series={data.series} />
    </>
  )
}
