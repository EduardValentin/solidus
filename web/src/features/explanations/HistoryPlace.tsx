import type { FigureExplanation } from '../../api/explanations.ts'
import { PART_HEADING } from './styles.ts'
import { withUnit } from './withUnit.ts'

const POSITIONS: Record<string, string> = {
  lowest: 'the lowest of',
  below_median: 'below the median of',
  at_median: 'at the median of',
  above_median: 'above the median of',
  highest: 'the highest of',
}

type Props = { ticker: string; unit: string; history: NonNullable<FigureExplanation['history']> }

export function HistoryPlace({ ticker, unit, history }: Props) {
  const { lowest, highest, latest, median_text, position, periods, period_type } = history
  const dated = ({ text, fiscal_year }: typeof latest) => `${withUnit(text, unit)} (FY${fiscal_year})`
  const points = [
    ['Lowest', dated(lowest)],
    ['Median', withUnit(median_text, unit)],
    ['Highest', dated(highest)],
    ['Latest', dated(latest)],
  ]
  return (
    <section>
      <h4 className={PART_HEADING}>In {ticker}'s own history</h4>
      <dl className="grid grid-cols-[auto_minmax(0,1fr)] gap-x-16 gap-y-4">
        {points.map(([name, text]) => (
          <div key={name} className="contents">
            <dt className="text-muted">{name}</dt>
            <dd>{text}</dd>
          </div>
        ))}
      </dl>
      <p className="mt-8">
        The latest value is {POSITIONS[position]} the last {periods} {period_type === 'FY' ? 'years' : 'quarters'}.
      </p>
    </section>
  )
}
