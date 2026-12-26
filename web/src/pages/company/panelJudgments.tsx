import type { ReactNode } from 'react'

import type { Panel, PanelData } from '../../api/panels.ts'
import type { JudgmentItem } from '../../api/research.ts'
import type { Run } from '../../api/runs.ts'
import { targetOf } from '../../features/research/anchors.ts'
import { JudgeAction } from '../../features/research/JudgeAction.tsx'
import type { JudgmentLookup } from '../../features/research/judgmentLookup.ts'
import { JudgmentMarker } from '../../features/research/JudgmentMarker.tsx'
import { RenewalMark } from '../../features/research/RenewalMark.tsx'
import { rowKey } from '../../panels/frame/rowKey.ts'

type Given = {
  ticker: string
  panel: Panel
  data: PanelData | undefined
  judgments: JudgmentLookup
  onRunStarted: (run: Run) => void
  /** On a phone a compact panel has no room to offer a judgment; it does at its other levels. */
  compact: boolean
}

/** What a panel shows of its judgments and offers to judge: in its title row, its footer and its rows. */
export function panelJudgments({ ticker, panel, data, judgments, onRunStarted, compact }: Given) {
  const frame = judgments.frame[panel.id] ?? []
  const rows = judgments.rows[panel.id] ?? {}
  const judged = new Set([...frame, ...Object.values(rows)].map((each) => targetOf(each.item)))

  const markerOf = (judgment: JudgmentItem) => (
    <JudgmentMarker key={judgment.item} ticker={ticker} judgment={judgment} onStarted={onRunStarted} />
  )
  const judge = (target: string, title: string, plain = false) => (
    <JudgeAction
      ticker={ticker}
      target={target}
      title={title}
      exists={judged.has(target)}
      plain={plain}
      onStarted={onRunStarted}
    />
  )

  const rowMarkers = Object.fromEntries(
    Object.entries(rows).map(([row, judgment]): [string, ReactNode] => [
      row,
      <>
        {markerOf(judgment)}
        {judgment.needs_renewal && <RenewalMark restsOn={judgment.rests_on} />}
      </>,
    ]),
  )
  const rowActions = Object.fromEntries(
    figuresOf(data).map(({ figure, label }): [string, ReactNode] => {
      const row = rowKey(figure)
      return [row, judge(figure.source === 'kpi' ? row : `line:${row}`, label)]
    }),
  )

  const outdated = new Set(frame.filter((each) => each.needs_renewal).map((each) => each.rests_on))

  return {
    controls: (
      <>
        {frame.map(markerOf)}
        {panel.broken === null && (
          <div className={compact ? 'max-tablet:hidden' : ''}>{judge(`panel:${panel.id}`, panel.title, true)}</div>
        )}
      </>
    ),
    renewal: outdated.size > 0 && [...outdated].map((restsOn) => <RenewalMark key={restsOn} restsOn={restsOn} />),
    rowMarkers,
    rowActions,
  }
}

function figuresOf(data: PanelData | undefined) {
  const series = data?.series.map(({ figure, label }) => ({ figure, label })) ?? []
  const rows = data?.table?.rows.map(({ figure, cells }) => ({ figure, label: cells[0].text })) ?? []
  return [...series, ...rows].flatMap(({ figure, label }) => (figure ? [{ figure, label }] : []))
}
