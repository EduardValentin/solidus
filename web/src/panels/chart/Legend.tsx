import { useId } from 'react'

import type { PanelData } from '../../api/panels.ts'
import { shortFigure } from '../../ui/format.ts'
import type { Drawn } from './drawn.ts'
import { Hatches, hatched } from './Hatches.tsx'
import { dashOf } from './marks.ts'

export const withUnit = ({ label, scale }: Drawn) => (scale.unit ? `${label} (${scale.unit})` : label)

/** The latest value and, with `periods`, the one a year before, as "Gross margin 42.9%, from 42.7% in FY2025". */
export function withLatest(each: Drawn, periods: PanelData['periods'] = []): string {
  const { label, unit, values } = each
  const latest = values.at(-1)
  if (latest == null) return withUnit(each)
  const now = periods.at(-1)
  const earlier = periods.findIndex(
    (period) => period.fiscal_year === now!.fiscal_year - 1 && period.fiscal_quarter === now!.fiscal_quarter,
  )
  const before = values[earlier]
  const from = before == null ? '' : `, from ${shortFigure(before, unit)} in ${periods[earlier].label}`
  return `${label} ${shortFigure(latest, unit)}${from}`
}

/** Names each series beside its mark, with its unit unless `words` says something else. */
export function Legend({ drawn, words = withUnit }: { drawn: Drawn[]; words?: (each: Drawn) => string }) {
  return (
    <ul className="mt-0 mb-12 flex list-none flex-wrap gap-x-18 gap-y-6 p-0 text-size-note text-legend">
      {drawn.map((each) => (
        <li
          key={each.key}
          className="flex items-center gap-6"
          style={each.shape === 'bar' ? undefined : { color: each.mark.latest }}
        >
          <Swatch drawn={each} />
          <span>{words(each)}</span>
        </li>
      ))}
    </ul>
  )
}

function Swatch({ drawn }: { drawn: Drawn }) {
  const id = useId()
  if (drawn.shape === 'line') {
    return (
      <svg aria-hidden="true" viewBox="0 0 18 10" className="w-18 shrink-0">
        <path d="M0 5h18" stroke={drawn.mark.latest} strokeWidth={3} strokeDasharray={dashOf(drawn.mark)} />
      </svg>
    )
  }
  return (
    <svg aria-hidden="true" viewBox="0 0 10 10" className="w-10 shrink-0">
      <Hatches id={id} drawn={[drawn]} />
      {drawn.shape === 'bar' ? (
        <rect width={10} height={10} rx={2} fill={hatched(id, drawn, true)} />
      ) : (
        <path d="M5 0l5 5-5 5-5-5Z" fill={drawn.mark.latest} />
      )}
    </svg>
  )
}
