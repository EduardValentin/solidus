import type { PanelData } from '../../api/panels.ts'
import { shownPeriodType } from '../../features/explanations/shownPeriodType.ts'
import { CellWords, DataTable } from '../../ui/DataTable.tsx'
import { unitWords, withMinusSign } from '../../ui/format.ts'
import type { PanelProps } from '../registry.ts'
import { figureRow } from './figureRow.tsx'

type Props = Pick<PanelProps, 'rowMarkers' | 'rowActions'> & { title: string; data: PanelData }

export function SeriesTable({ title, data, ...actions }: Props) {
  const series = data.series.filter((each) => each.missing === null)
  const units = new Set(series.map((each) => unitWords(each.unit)))
  const periodType = shownPeriodType(data)
  const shared = units.size === 1 ? [...units][0] : null
  return (
    <DataTable
      caption={title}
      unit={shared || 'Figure'}
      columns={data.periods.toReversed().map(({ label, period_end }, index) => ({
        key: label,
        label,
        fullLabel: period_end ? label + ', ended ' + period_end : undefined,
        latest: index === 0,
      }))}
      rows={series.map(({ key, figure, label, unit, points }) => ({
        key,
        ...figureRow(
          data.company,
          periodType,
          figure,
          label,
          actions,
          shared === null && unit ? label + ' (' + unitWords(unit) + ')' : label,
        ),
        values: Object.fromEntries(
          points.map((point, i) => [
            data.periods[i].label,
            point.value === null ? <CellWords>{point.text}</CellWords> : withMinusSign(point.text),
          ]),
        ),
      }))}
    />
  )
}
