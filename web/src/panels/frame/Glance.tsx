import type { ReactNode } from 'react'

import type { PanelData } from '../../api/panels.ts'
import { shortFigure, signedPercent, withMinusSign } from '../../ui/format.ts'
import { Stat, StatPeriod, StatSkeleton } from '../../ui/Stat.tsx'
import { kindOf } from '../registry.ts'
import { newestFirst } from './periodOrder.ts'
import { DirectedChange, headlineDirection } from './direction.tsx'

const shortLabels: Record<string, string> = {
  'Return on invested capital': 'ROIC',
  'Diluted earnings per share': 'Diluted EPS',
}

type Label = { title: string; status?: ReactNode }

export function GlanceSkeleton({ title, status }: Label) {
  return <StatSkeleton status={status} label={shortLabels[title] ?? title} />
}

export function Glance({ title, data, onOpen, status }: Label & { data: PanelData | undefined; onOpen?: () => void }) {
  const label = shortLabels[title] ?? title
  const empty = <Stat status={status} label={label} fullLabel={title} onOpen={onOpen} value={null} />
  if (!data || data.unavailable || kindOf(data.type).isEmpty(data)) return empty
  const { headline, table, series } = data
  if (!headline) {
    const row = table && newestFirst(table).rows[table.preview_rows[0] ?? 0]?.cells
    const count = table?.rows.length ?? series.length
    if (!count) return empty
    const latest = series[0]?.points.at(-1)
    return (
      <Stat
        status={status}
        label={label}
        fullLabel={title}
        onOpen={onOpen}
        value={withMinusSign(row?.[1]?.text ?? latest?.text ?? (count === 1 ? '1 row' : count + ' rows'))}
        comparison={row?.[0]?.text ?? series[0]?.label}
      />
    )
  }
  const { value, unit, history } = headline
  return (
    <Stat
      status={status}
      label={label}
      fullLabel={title}
      onOpen={onOpen}
      value={value === null ? null : shortFigure(value, unit ?? '')}
      comparison={<Comparison headline={headline} title={title} />}
      trend={history.some((point) => point !== null) ? history : undefined}
    />
  )
}

type Headline = NonNullable<PanelData['headline']>

function Comparison({ headline, title }: { headline: Headline; title: string }) {
  const { label, previous_period, change_pct } = headline
  const difference = change(headline)
  return (
    <>
      {title !== label && <span>{label} </span>}
      {difference}
      {difference && previous_period && (
        <>
          {' '}
          <span className="inline-block">
            {change_pct !== null ? 'vs ' : '· '}
            <StatPeriod period={previous_period} />
          </span>
        </>
      )}
    </>
  )
}

function change(headline: Headline) {
  const { value, previous, change_pct, unit } = headline
  if (value === null || (change_pct === null && previous === null)) return null
  const direction = headlineDirection(headline)
  if (change_pct !== null) return <DirectedChange direction={direction}>{signedPercent(change_pct)}</DirectedChange>
  const before = shortFigure(previous!, unit ?? '')
  if (before === shortFigure(value, unit ?? '')) return <DirectedChange direction={direction}>No change</DirectedChange>
  return (
    <DirectedChange direction={direction}>
      {value > previous! ? '↑' : '↓'} from {before}
    </DirectedChange>
  )
}
