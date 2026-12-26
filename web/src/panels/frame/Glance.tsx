import type { ReactNode } from 'react'

import type { PanelData } from '../../api/panels.ts'
import { shortFigure, signedPercent, withMinusSign } from '../../ui/format.ts'
import { Change, Stat, StatPeriod, StatSkeleton } from '../../ui/Stat.tsx'
import { newestFirst } from '../built-table/periodOrder.ts'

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
  if (!data || data.unavailable || (!data.headline && !data.series.length && !data.table?.rows.length))
    return <Stat status={status} label={label} fullLabel={title} onOpen={onOpen} value={null} />
  const { headline, table, series } = data
  if (!headline) {
    const row = table && newestFirst(table).rows[table.preview_rows[0] ?? 0]?.cells
    const count = table?.rows.length ?? series.length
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

function change({ value, previous, change_pct, unit }: Headline) {
  if (value === null) return null
  if (change_pct !== null) {
    const amount = signedPercent(change_pct)
    const tone = amount.startsWith('+') ? 'gain' : amount.startsWith('−') ? 'loss' : 'neutral'
    return <Change tone={tone}>{amount}</Change>
  }
  if (previous === null) return null
  const before = shortFigure(previous, unit ?? '')
  if (before === shortFigure(value, unit ?? '')) return <Change tone="neutral">No change</Change>
  const up = value > previous
  return (
    <Change tone={up ? 'gain' : 'loss'}>
      {up ? '↑' : '↓'} from {before}
    </Change>
  )
}
