import { type ReactNode, useContext } from 'react'

import type { Panel } from '../../api/panels.ts'
import type { Run } from '../../api/runs.ts'
import type { JudgmentLookup } from '../../features/research/judgmentLookup.ts'
import { PanelRow } from '../../features/company/CompanyLayout.tsx'
import { StatStrip } from '../../ui/Stat.tsx'
import { AllDataVisit } from './allDataVisit.ts'
import { panelRows } from './gridPlace.ts'
import { PanelSlot } from './PanelSlot.tsx'
import { readingLevel } from '../../panels/frame/levels.ts'

type Props = {
  ticker: string
  panels: Panel[]
  heading?: ReactNode
  hideFirstTitle?: boolean
  judgments: JudgmentLookup
  onRunStarted: (run: Run) => void
}

export function PanelGrid({ panels, hideFirstTitle, ...props }: Props) {
  const visit = useContext(AllDataVisit)
  const shown = panels.map((panel) => ({ ...panel, level: readingLevel(panel) }))
  return (
    <div className="@container grid min-w-0 gap-6 medium:gap-8">
      {panelRows(shown, visit).map(({ kind, panels }) => {
        const content = panels.map((panel) => (
          <PanelSlot
            key={panel.id}
            {...props}
            subjectTitle={hideFirstTitle && panel.id === shown[0]?.id}
            panel={panel}
            level={visit.has(panel.id) ? 'all_data' : panel.level}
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
