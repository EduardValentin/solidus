import { useNavigate } from 'react-router'

import type { CompanyStatus } from '../../api/companies.ts'
import type { PeriodType } from '../../api/panels.ts'
import type { Run } from '../../api/runs.ts'
import type { JudgmentLookup } from '../../features/research/judgmentLookup.ts'
import { ResearchOverview } from '../../features/research/ResearchOverview.tsx'
import { AskQuestion } from '../../features/thread/AskQuestion.tsx'
import { LatestQuestions } from '../../features/thread/LatestQuestions.tsx'
import { JumpToStatement } from './JumpToStatement.tsx'
import type { PageTab } from '../../features/company/pageTabs.ts'
import { PanelGrid } from './PanelGrid.tsx'
import { PeersEditor } from './PeersEditor.tsx'

type Props = {
  ticker: string
  company: CompanyStatus | undefined
  tab: PageTab
  periodType: PeriodType
  judgments: JudgmentLookup
  onRunStarted: (run: Run) => void
}

export function TabContent({ ticker, company, tab, periodType, judgments, onRunStarted }: Props) {
  const panels = tab.panels

  return (
    <div className="grid min-w-0 gap-4">
      {tab.key === 'statements' && <JumpToStatement panels={panels} />}
      <PanelGrid
        ticker={ticker}
        panels={panels}
        periodType={periodType}
        judgments={judgments}
        onRunStarted={onRunStarted}
      />
      {tab.key === 'peers' && <PeersEditor ticker={ticker} />}
      {tab.key === 'overview' && company?.loaded_at && <OverviewEnd company={company} onRunStarted={onRunStarted} />}
    </div>
  )
}

/** After the panels of Overview, outside what Arrange moves: the research and the questions. */
function OverviewEnd({ company, onRunStarted }: { company: CompanyStatus; onRunStarted: (run: Run) => void }) {
  const navigate = useNavigate()
  const { ticker } = company
  const toQuestion = (questionId: number) =>
    navigate({ pathname: `/companies/${ticker}/questions`, hash: `#question-${questionId}` })

  return (
    <>
      <ResearchOverview company={company} onStarted={onRunStarted} />
      <LatestQuestions ticker={ticker} />
      <AskQuestion ticker={ticker} onSent={toQuestion} />
    </>
  )
}
