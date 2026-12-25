import { DataTable } from '../frame/DataTable.tsx'
import { shownAt } from '../frame/levels.ts'
import { MissingSeries } from '../frame/MissingSeries.tsx'
import type { PanelProps } from '../registry.ts'

export function Table({ data, level }: PanelProps) {
  return (
    <>
      <DataTable
        title={level === 'all_data' ? `${data.title}, exact values` : data.title}
        data={shownAt(level, data)}
      />
      <MissingSeries series={data.series} />
    </>
  )
}
