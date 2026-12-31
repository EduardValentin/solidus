import { ChartNoAxesCombined, Expand } from 'lucide-react'
import { useState } from 'react'

import { useIndicatorsData, usePrices, useSeries, type Indicator, type PriceHistory } from '../../api/market.ts'
import { Button } from '../../ui/Button.tsx'
import type { Navigation, WindowBounds } from '../../ui/ChartWindow.tsx'
import { Dialog } from '../../ui/Dialog.tsx'
import { ReadState } from '../../ui/ReadState.tsx'
import { Indicators, keyOf, nameOf } from './Indicators.tsx'
import { dayLabel, money, PricePlot } from '../../ui/PricePlot.tsx'
import { shortFigure } from '../../ui/format.ts'
import { PricePerformance } from '../../ui/PricePerformance.tsx'
import { SegmentedControl } from '../../ui/SegmentedControl.tsx'
import { Facts } from '../../ui/Facts.tsx'

export function MarketOverview({ ticker }: { ticker: string }) {
  const prices = usePrices(ticker)
  return (
    <ReadState read={prices} what="Price history">
      {(snapshot) =>
        snapshot?.history.days.length ? (
          <Market key={ticker} ticker={ticker} history={snapshot.history} source={snapshot.source} />
        ) : (
          <p className="text-control text-secondary">
            No price history. Refresh to load prices.
          </p>
        )
      }
    </ReadState>
  )
}

function TrailingStat({ ticker, name, label }: { ticker: string; name: string; label: string }) {
  const { data, isPending, isError } = useSeries({
    company: ticker,
    source: name === 'eps' ? 'metric' : 'line_item',
    name,
    period_type: 'TTM',
  })
  const latest = data?.points.at(-1)
  const value = data && latest?.value != null ? shortFigure(latest.value, data.unit) : null
  return (
    <Facts
      stacked
      facts={[
        [
          label + ' (TTM)',
          <>
            <strong className="font-semibold">{isPending ? '…' : isError ? 'Unavailable' : (value ?? '—')}</strong>
            {latest?.period_end && <div className="text-caption text-quiet">to {dayLabel(latest.period_end)}</div>}
          </>,
        ],
      ]}
    />
  )
}

function Market({ ticker, history, source }: { ticker: string; history: PriceHistory; source: string }) {
  const [expanded, setExpanded] = useState(false)
  const [layout, setLayout] = useState<'overlay' | 'stacked'>('overlay')
  const [choosing, setChoosing] = useState(false)
  const [range, change] = useState<WindowBounds | string>('1y')
  const [averages, setAverages] = useState<string[]>([])
  const [selected, setSelected] = useState<Indicator[]>([])
  const [hidden, setHidden] = useState<string[]>([])
  const count = history.days.length
  const picked = typeof range === 'string' ? range : undefined
  const periodStart = picked ? history.performance?.[picked]?.start : undefined
  const bounds = typeof range === 'string' ? undefined : range
  const size = Math.min(count, bounds?.size ?? (periodStart === undefined ? 252 : count - periodStart))
  const start = Math.min(count - size, bounds?.start ?? count)
  const view: Navigation = { count, size, start, change, min: 2, reset: () => change('1y') }
  const reads = useIndicatorsData(selected)
  const overlays = selected.map((item, index) => ({
    key: keyOf(item),
    label: nameOf(item),
    unit: item.unit,
    points: reads[index].data?.points ?? [],
    status: reads[index].isPending ? 'Loading' : reads[index].isError ? 'Unavailable' : undefined,
  }))
  const daily = history.change_pct
  function resetVisibility(key: string) {
    const keys = [...averages, ...selected.map(keyOf)]
    const lastVisible = keys.includes(key) && keys.every((each) => each === key || hidden.includes(each))
    setHidden(hidden.filter((each) => each !== key && !(lastVisible && each === 'price')))
  }
  const toggleAverage = (key: string) => {
    resetVisibility(key)
    setAverages(averages.includes(key) ? averages.filter((each) => each !== key) : [...averages, key])
  }
  const toggle = (item: Indicator) => {
    resetVisibility(keyOf(item))
    const rest = selected.filter((each) => keyOf(each) !== keyOf(item))
    setSelected(rest.length === selected.length ? [...selected, item] : rest)
  }
  const quote = (
    <div className="flex min-w-0 flex-1 flex-wrap items-baseline gap-x-3 gap-y-1">
      <strong className="text-title font-semibold medium:text-display">{money(history.close.at(-1)!)}</strong>
      {daily !== null && (
        <span className={daily < 0 ? 'text-loss' : 'text-gain'}>
          {daily > 0 && '+'}
          {daily.toFixed(2)}%<span className="max-medium:sr-only"> vs previous close</span>
        </span>
      )}
      <span className="basis-full text-caption text-quiet">
        Daily close · {dayLabel(history.days.at(-1)!)} · {source}
      </span>
    </div>
  )
  const hasIndicators = averages.length + selected.length > 0
  const chart = (full: boolean) => (
    <>
      <div className="mb-3 flex flex-wrap items-center justify-between gap-1">
        {!(full && hasIndicators) && quote}
        {full && hasIndicators && (
          <SegmentedControl
            label="Indicator layout"
            options={[{ label: 'Overlay', value: 'overlay' }, { label: 'Stacked', value: 'stacked' }]}
            value={layout}
            onChange={setLayout}
          />
        )}
        <Button variant="plain" icon={ChartNoAxesCombined} aria-haspopup="dialog" onClick={() => setChoosing(true)}>
          Indicators
        </Button>
        {!full && (
          <Button variant="plain" icon={Expand} aria-haspopup="dialog" onClick={() => setExpanded(true)}>
            <span className="max-medium:sr-only">Full chart</span>
          </Button>
        )}
      </div>
      <PricePlot
        history={history}
        view={view}
        averages={averages}
        expanded={full}
        stacked={full && hasIndicators && layout === 'stacked'}
        overlays={overlays}
        hidden={hidden}
        onHidden={setHidden}
        removeAverage={toggleAverage}
        removeOverlay={(index) => toggle(selected[index])}
      />
      <PricePerformance history={history} view={view} picked={picked} pick={change} />
      {choosing && full === expanded && (
        <Indicators
          ticker={ticker}
          available={Object.keys(history.averages).filter((key) => Number(key) <= count)}
          {...{ averages, selected, toggleAverage, toggle }}
          apply={(sizes, items) => {
            setHidden([])
            setAverages(sizes)
            setSelected(items)
            setChoosing(false)
          }}
          close={() => setChoosing(false)}
        />
      )}
    </>
  )
  return (
    <section aria-label="Price overview" className="min-w-0 pb-4 tabular-nums">
      {chart(false)}
      <div className="mt-4 grid grid-cols-2 gap-x-4 gap-y-5 border-t border-rule pt-6 text-heading medium:grid-cols-3 large:grid-cols-6">
        {[
          ['Previous close', count > 1 ? money(history.close[count - 2]) : '—'],
          ['52-week low (close)', money(history.low)],
          ['52-week high (close)', money(history.high)],
        ].map(([label, value]) => (
          <Facts key={label} stacked facts={[[label, <strong className="font-semibold">{value}</strong>]]} />
        ))}
        <TrailingStat ticker={ticker} name="revenue" label="Revenue" />
        <TrailingStat ticker={ticker} name="net_income" label="Net income" />
        <TrailingStat ticker={ticker} name="eps" label="Diluted EPS" />
      </div>
      {expanded && (
        <Dialog open wide="screen" title={ticker + ' · Full chart'} onClose={() => setExpanded(false)}>
          {chart(true)}
        </Dialog>
      )}
    </section>
  )
}
