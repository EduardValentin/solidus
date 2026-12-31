import type { ReactNode } from 'react'

import type { Panel, PanelData } from '../../api/panels.ts'
import type { JudgmentItem } from '../../api/research.ts'
import type { Run } from '../../api/runs.ts'
import { targetOf } from '../../features/research/anchors.ts'
import { JudgeAction } from '../../features/research/JudgeAction.tsx'
import type { JudgmentLookup } from '../../features/research/judgmentLookup.ts'
import { JudgmentMarker } from '../../features/research/JudgmentMarker.tsx'
import { RenewalMark } from '../../features/research/RenewalMark.tsx'
import { useJudgeItem } from '../../features/research/useJudgeItem.ts'
import { rowKey } from '../../panels/frame/rowKey.ts'

type Given = {
  ticker: string
  panel: Panel
  data: PanelData | undefined
  judgments: JudgmentLookup
  onRunStarted: (run: Run) => void
}

/** What a panel shows of its judgments and offers to judge: in its title row, its footer and its rows. */
export function usePanelJudgments({ ticker, panel, data, judgments, onRunStarted }: Given) {
  const target = 'panel:' + panel.id
  const { item, dialog } = useJudgeItem({
    ticker, target, title: panel.title, exists: judgments.written.has(target), onStarted: onRunStarted,
  })
  const frame = judgments.frame[panel.id] ?? []
  const rows = judgments.rows[panel.id] ?? {}

  const markerOf = (judgment: JudgmentItem) => (
    <JudgmentMarker key={judgment.item} ticker={ticker} judgment={judgment} onStarted={onRunStarted} />
  )
  const judge = (target: string, title: string) => (
    <JudgeAction
      ticker={ticker}
      target={target}
      title={title}
      exists={judgments.written.has(target)}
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

  const judged = frame.some((entry) => targetOf(entry.item) === target)
  return {
    markers: frame.length > 0 && (
      <div className="flex flex-wrap items-center gap-x-1">
        {frame.map((entry) => (
          <div key={entry.item} className="flex items-center">
            {markerOf(entry)}
            {panel.broken === null && (
              <JudgeAction plain ticker={ticker} target={targetOf(entry.item)} title={entry.title} exists onStarted={onRunStarted} />
            )}
          </div>
        ))}
      </div>
    ),
    actions: panel.broken === null && !judged ? [item] : [],
    dialog,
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
