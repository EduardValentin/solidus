import { Facts } from '../../ui/Facts.tsx'
import type { FigureExplanation } from '../../api/explanations.ts'
import { SectionHeading } from '../../ui/Panel.tsx'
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
  const points: [string, string][] = [
    ['Lowest', dated(lowest)],
    ['Median', withUnit(median_text, unit)],
    ['Highest', dated(highest)],
    ['Latest', dated(latest)],
  ]
  return (
    <section>
      <div className="mt-4 mb-1">
        <SectionHeading as="h4" size="group" title={<>In {ticker}'s own history</>} />
      </div>
      <Facts facts={points} />
      <p className="mt-2">
        The latest value is {POSITIONS[position]} the last {periods} {period_type === 'FY' ? 'years' : 'quarters'}.
      </p>
    </section>
  )
}
