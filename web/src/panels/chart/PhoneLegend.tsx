import { ChartRanges } from '../../ui/ChartRanges.tsx'
import type { Navigation } from '../../ui/ChartWindow.tsx'
import { withMinusSign } from '../../ui/format.ts'
import { Legend } from './Legend.tsx'
import type { Chart } from './useChart.ts'

type Props = { chart: Chart; view: Navigation; period: number; inspecting: boolean }

export function PhoneLegend({ chart, view, period, inspecting }: Props) {
  const years = (chart.perYear === 1 ? [3, 5, 10] : [1, 3, 5]).filter((n) => n * chart.perYear < view.count)
  const atEnd = view.start + view.size === view.count
  const values = new Map(chart.shown.series.map(({ key, points, unit }) => {
    const point = points[period]
    return [key, point.value === null ? point.text : figure(point.text, unit ?? '')]
  }))
  return (
    <div className={inspecting ? 'mt-2 rounded-control bg-raised px-2 shadow-floating' : 'mt-2 px-2'}>
      <div className="flex min-h-11 flex-wrap items-center justify-between gap-x-1 border-b border-rule">
        <strong className={inspecting ? 'invisible' : undefined}>{chart.shown.periods[period].label}</strong>
        {(years.length > 0 || view.size < view.count) && (
          <ChartRanges
            years={years}
            active={atEnd ? (view.size === view.count ? null : view.size / chart.perYear) : undefined}
            choose={(n) => chart.chooseRange(n ? { last: n } : 'all')}
          />
        )}
      </div>
      <Legend entries={chart.legend} onToggle={chart.toggle} onShowAll={chart.showAll} values={values} />
    </div>
  )
}

function figure(text: string, unit: string) {
  const value = withMinusSign(text)
  if (unit === 'USD' || unit === 'USD per share') {
    const dollars = value.startsWith('−') ? '−$' + value.slice(1) : '$' + value
    return unit === 'USD' ? dollars + 'M' : dollars
  }
  if (unit === 'days') return value + ' days'
  if (unit === 'shares') return value + 'M'
  return value
}
