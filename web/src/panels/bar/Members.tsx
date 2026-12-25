import type { PanelData } from '../../api/panels.ts'
import { signedPercent, withMinusSign } from '../../ui/format.ts'

type Props = { data: PanelData; members: NonNullable<PanelData['members']> }

const CELL = 'border-b border-border p-10'

/** The parts of a breakdown in its latest year, each with its growth. */
export function Members({ data, members }: Props) {
  const comparedWith = members.find((each) => each.compared_with !== null)?.compared_with
  const period = data.headline?.last_known?.period ?? data.headline?.period ?? data.periods.at(-1)?.label
  return (
    <table className="my-12 w-full border-separate border-spacing-0 text-right text-size-note wrap-normal">
      <thead className="text-muted">
        <tr>
          <th scope="col" className={`${CELL} text-left font-label`}>
            Part
          </th>
          <th scope="col" className={`${CELL} font-label text-newest`}>
            {period} (USD millions)
          </th>
          <th scope="col" className={`${CELL} font-label`}>
            {comparedWith ? `vs ${comparedWith}` : 'YoY'}
          </th>
        </tr>
      </thead>
      <tbody>
        {members.map(({ label, text, growth_pct }) => (
          <tr key={label}>
            <th scope="row" className={`${CELL} text-left font-label`}>
              {label}
            </th>
            <td className={`${CELL} text-newest`}>{withMinusSign(text)}</td>
            <td className={`${CELL} whitespace-nowrap ${toneOf(growth_pct)}`}>{growth_pct === null ? '—' : signedPercent(growth_pct)}</td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}

function toneOf(growth: number | null) {
  const words = growth === null ? '' : signedPercent(growth)
  return words.startsWith('+') ? 'text-fine' : words.startsWith('−') ? 'text-concern' : 'text-muted'
}
