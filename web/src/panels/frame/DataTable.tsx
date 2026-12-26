import type { PanelData } from '../../api/panels.ts'
import { ExplainRow } from '../../features/explanations/ExplainRow.tsx'
import { shownPeriodType } from '../../features/explanations/shownPeriodType.ts'
import { unitWords, withMinusSign } from '../../ui/format.ts'
import type { PanelProps } from '../registry.ts'
import { rowKey } from './rowKey.ts'
import { CELL, NEWEST, ROW_HEADING, ScrollRegion } from './tableParts.tsx'

type Props = Pick<PanelProps, 'rowMarkers' | 'rowActions'> & { title: string; data: PanelData }

export function DataTable({ title, data, rowMarkers, rowActions }: Props) {
  const series = data.series.filter((each) => each.missing === null)
  const units = new Set(series.map((each) => unitWords(each.unit)))
  const periodType = shownPeriodType(data)
  const shared = units.size === 1 ? [...units][0] : null

  return (
    <ScrollRegion label={title}>
      <thead className="text-muted">
        <tr>
          <th scope="col" className={ROW_HEADING}>
            {shared || 'Figure'}
          </th>
          {data.periods.toReversed().map((period, index) => (
            <th key={period.label} scope="col" className={`${CELL} font-label ${index === 0 ? NEWEST : ''}`}>
              {period.label}
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {series.map((each) => (
          <ExplainRow
            key={each.key}
            explained={each.figure && { ticker: data.company, figure: each.figure, periodType }}
            label={each.label}
            marker={each.figure && rowMarkers?.[rowKey(each.figure)]}
            action={each.figure && rowActions?.[rowKey(each.figure)]}
            heading={shared === null && each.unit ? `${each.label} (${unitWords(each.unit)})` : each.label}
            headingClass={ROW_HEADING}
            columns={data.periods.length + 1}
          >
            {each.points.toReversed().map((point, index) => (
              <td key={data.periods.at(-1 - index)?.label} className={`${CELL} ${index === 0 ? NEWEST : ''}`}>
                {withMinusSign(point.text)}
              </td>
            ))}
          </ExplainRow>
        ))}
      </tbody>
    </ScrollRegion>
  )
}
