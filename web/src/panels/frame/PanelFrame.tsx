import { useId, useLayoutEffect, useRef, useState, type ReactNode } from 'react'

import type { Level, Panel, PanelData } from '../../api/panels.ts'
import { ExplainControl, type ExplainTarget } from '../../features/explanations/ExplainControl.tsx'
import { descriptionOf, shownPeriodType } from '../../features/explanations/shownPeriodType.ts'
import { rangeWords } from '../chart/chartRange.ts'
import { chartViewKey, useChartView } from '../chart/chartViews.ts'
import { Button } from '../../ui/Button.tsx'
import { DetailSlider } from './DetailSlider.tsx'
import { gapWords } from './gapNotes.ts'
import { periodsAt } from './levels.ts'
import { drawsPlot, PanelBody, type BodyProps } from './PanelBody.tsx'
import { hasPlot } from '../registry.ts'
import { useLevelDrag } from './useLevelDrag.ts'

const HERO =
  'relative isolate border-hero-edge bg-hero before:absolute before:inset-0 before:-z-10 before:rounded-[inherit] before:bg-[radial-gradient(ellipse_at_10%_0%,var(--color-glow),transparent_70%)]'

type Props = Omit<BodyProps, 'larger'> & {
  ticker: string
  onLevel: (level: Level) => void
  saveError?: string | null
  /** A word beside the title, such as what its periods are. */
  mark?: string | null
  /** What stands in the title row; on a narrow panel it has a line of its own below the title. */
  controls?: ReactNode
  /** What the footer says of judgments that rest on an older period. */
  renewal?: ReactNode
  hero?: boolean
  /** Half as wide on a phone, where only the figure and the control stay. */
  compact?: boolean
}

export function PanelFrame(props: Props) {
  const { ticker, mark, controls, renewal, onLevel, saveError, hero = false, compact = false, ...body } = props
  const { panel, data, level } = body
  const heading = useId()
  const { frame, choose } = useTopKept(level, onLevel)
  const drag = useLevelDrag(level, choose)
  const pinned = level === 'all_data' ? 'sticky bottom-0 pb-[max(var(--space-6),env(safe-area-inset-bottom))]' : ''

  const { range } = useChartView(data ? chartViewKey(data) : '')
  const gap = data && gapWords(data, panel.type, level, range)
  const [isLarger, setIsLarger] = useState(false)
  const opener = useRef<HTMLButtonElement>(null)

  function closeLarger() {
    setIsLarger(false)
    opener.current?.focus()
  }

  const room = compact
    ? 'max-tablet:px-10 max-tablet:pt-6 max-tablet:pb-2'
    : 'max-tablet:px-14 max-tablet:pt-14 max-tablet:pb-9'
  const surface = hero ? HERO : 'border-border bg-panel'

  return (
    <section
      ref={frame}
      id={`panel-${panel.id}`}
      aria-labelledby={heading}
      tabIndex={-1}
      className={`@container flex h-full min-w-0 flex-col rounded-panel border px-20 pt-14 pb-12 ${room} ${surface}`}
    >
      <div className="flex min-h-target flex-wrap items-center gap-x-9 @min-[441px]:flex-nowrap">
        <div className="flex min-w-0 flex-1 flex-wrap items-baseline gap-x-9 @min-[441px]:min-w-row-label">
          <h3 id={heading} className={`m-0 ${compact ? 'max-tablet:text-size-note' : ''}`}>
            {panel.title}
          </h3>
          {mark && <span className="text-size-caption text-muted">{mark}</span>}
        </div>
        {controls && (
          <div className="order-last flex w-full flex-wrap items-center gap-x-9 @min-[441px]:order-none @min-[441px]:w-auto @min-[441px]:min-w-0 @min-[441px]:justify-end">
            {controls}
          </div>
        )}
        {drawsPlot(panel, level, data) && (
          <Button
            ref={opener}
            variant="plain"
            aria-haspopup="dialog"
            className="px-4 text-size-note text-accent"
            onClick={() => setIsLarger(true)}
          >
            <span aria-hidden="true">⤢</span>
            Larger view
          </Button>
        )}
        <ExplainControl label={panel.title} target={explainTarget(ticker, panel, data)} />
      </div>
      <div className="flex flex-1 flex-col" {...drag}>
        <PanelBody {...body} larger={isLarger ? { onClose: closeLarger } : undefined} />
      </div>
      {gap && (
        <p className="mt-12 text-size-caption text-watch">
          <span aria-hidden="true">△ </span>
          {gap}
        </p>
      )}
      <div
        className={`mt-12 flex flex-wrap items-center justify-between gap-4 border-t border-border pt-6 text-size-caption text-muted ${hero ? 'bg-hero' : 'bg-panel'} ${pinned}`}
      >
        <span className={compact ? 'max-tablet:hidden' : ''}>{data && footerWords(panel.type, level, data)}</span>
        <DetailSlider title={panel.title} level={level} onLevel={choose} />
        {renewal && <div className="flex w-full flex-wrap gap-4">{renewal}</div>}
        {saveError && (
          <p role="alert" className="w-full text-concern">
            {saveError}
          </p>
        )}
      </div>
    </section>
  )
}

/** A panel over one stored figure explains that figure; any other explains its type and lists its series. */
function explainTarget(ticker: string, panel: Panel, data: PanelData | undefined): ExplainTarget {
  const only = panel.type === 'figure' && panel.broken === null && data?.series.length === 1 ? data.series[0] : null
  if (!data || !only?.figure || only.missing !== null) return { kind: 'panel', ticker, panel, data }
  const periodType = descriptionOf(panel, only)?.period_type ?? shownPeriodType(data)
  return { kind: 'figure', ticker, figure: only.figure, periodType }
}

/** Keeps the panel's top where it was in view when a change of level changes its height. */
function useTopKept(level: Level, onLevel: (level: Level) => void) {
  const frame = useRef<HTMLElement>(null)
  const topBefore = useRef<number | null>(null)

  useLayoutEffect(() => {
    if (topBefore.current === null) return
    const moved = frame.current!.getBoundingClientRect().top - Math.max(-12, topBefore.current)
    topBefore.current = null
    if (moved !== 0) window.scrollBy(0, moved)
  }, [level])

  function choose(next: Level) {
    topBefore.current = frame.current!.getBoundingClientRect().top
    onLevel(next)
  }

  return { frame, choose }
}

/** A chart names its range on a line of its own, so its footer says what one period is. */
function footerWords(type: string, level: Level, data: PanelData) {
  if (level !== 'glance' && hasPlot(type) && data.periods.length > 0) {
    return shownPeriodType(data) === 'Q' ? 'Quarterly' : 'Annual'
  }
  return rangeWords(periodsAt(level, data.periods))
}
