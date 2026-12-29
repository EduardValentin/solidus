import { useContext, useEffect, useRef } from 'react'

import type { Panel, PeriodType } from '../../api/panels.ts'
import type { Run } from '../../api/runs.ts'
import type { JudgmentLookup } from '../../features/research/judgmentLookup.ts'
import { PanelRow } from '../../features/company/CompanyLayout.tsx'
import { StatStrip } from '../../ui/Stat.tsx'
import { AllDataVisit } from './allDataVisit.ts'
import { panelRows } from './gridPlace.ts'
import { keepInView } from '../../features/company/keepInView.ts'
import { PanelSlot } from './PanelSlot.tsx'
import { followsSwitch } from './tabPeriods.ts'
import { usePanelLevels } from './usePanelLevels.ts'

type Props = {
  ticker: string
  panels: Panel[]
  periodType: PeriodType
  judgments: JudgmentLookup
  onRunStarted: (run: Run) => void
}

export function PanelGrid({ panels, ...props }: Props) {
  const visit = useContext(AllDataVisit)
  const { shown, choose, changes } = usePanelLevels(props.ticker, panels)
  const stop = useRef<() => void>(undefined)
  useEffect(() => () => stop.current?.(), [])
  function follow(id: number) {
    stop.current?.()
    stop.current = followPanel(id)
  }
  const amongQuarters = props.periodType === 'Q' && followsSwitch(panels)
  return (
    <div className="@container grid min-w-0 gap-6 medium:gap-8">
      {panelRows(shown, visit.panels).map(({ kind, panels }) => {
        const content = panels.map((panel) => (
          <PanelSlot
            key={panel.id}
            {...props}
            panel={panel}
            amongQuarters={amongQuarters}
            level={visit.panels.has(panel.id) ? 'all_data' : panel.level}
            saveError={changes[panel.id]?.error}
            onLevel={(next) => {
              follow(panel.id)
              visit.end(panel.id)
              if (next !== panel.level) choose(panel.id, next)
            }}
          />
        ))
        return kind === 'stats' ? (
          <StatStrip key={panels[0].id}>{content}</StatStrip>
        ) : (
          <PanelRow key={panels[0].id} kind={kind}>
            {content}
          </PanelRow>
        )
      })}
    </div>
  )
}

/** The saved level can move the panel to a different row, replacing the focused control. */
function followPanel(id: number) {
  const find = () => document.getElementById('panel-' + id)
  let frame = find()!
  const inset = parseFloat(document.documentElement.style.scrollPaddingTop) || 0
  const top = Math.max(inset, frame.getBoundingClientRect().top)
  return keepInView(find, (next) => {
    if (frame !== next) {
      frame = next
      frame.querySelector<HTMLElement>(':scope > button, [data-panel-actions]')?.focus({ preventScroll: true })
    }
    const moved = frame.getBoundingClientRect().top - top
    if (Math.abs(moved) >= 1) window.scrollBy(0, moved)
  })
}
