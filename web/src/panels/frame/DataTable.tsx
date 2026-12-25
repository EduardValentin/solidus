import type { PanelData } from '../../api/panels.ts'
import { withMinusSign } from '../../ui/format.ts'
import { CELL, NEWEST, ROW_HEADING, ScrollRegion } from './tableParts.tsx'

const UNIT_WORDS: Record<string, string> = { USD: 'USD millions', shares: 'Shares millions', percent: '%' }

const unitWords = (unit: string | null) => (unit ? (UNIT_WORDS[unit] ?? unit) : '')

export function DataTable({ title, data }: { title: string; data: PanelData }) {
  const series = data.series.filter((each) => each.missing === null)
  const units = new Set(series.map((each) => unitWords(each.unit)))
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
          <tr key={each.key}>
            <th scope="row" className={ROW_HEADING}>
              {shared === null && each.unit ? `${each.label} (${unitWords(each.unit)})` : each.label}
            </th>
            {each.points.toReversed().map((point, index) => (
              <td key={data.periods.at(-1 - index)?.label} className={`${CELL} ${index === 0 ? NEWEST : ''}`}>
                {withMinusSign(point.text)}
              </td>
            ))}
          </tr>
        ))}
      </tbody>
    </ScrollRegion>
  )
}
