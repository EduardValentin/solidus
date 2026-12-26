import { useNavigate } from 'react-router'

import type { CompanyStatus } from '../../api/companies.ts'
import type { Layout, PeriodType } from '../../api/panels.ts'
import type { Run } from '../../api/runs.ts'
import type { JudgmentLookup } from '../../features/research/judgmentLookup.ts'
import { ResearchOverview } from '../../features/research/ResearchOverview.tsx'
import { AskQuestion } from '../../features/thread/AskQuestion.tsx'
import { LatestQuestions } from '../../features/thread/LatestQuestions.tsx'
import { isChart } from '../../panels/registry.ts'
import { useIsPhone } from '../../ui/useIsPhone.ts'
import { JumpToStatement } from './JumpToStatement.tsx'
import { phoneOrder, type PageTab } from './pageTabs.ts'
import { PanelGrid } from './PanelGrid.tsx'
import { PeersEditor } from './PeersEditor.tsx'
import { periodWords } from './tabPeriods.ts'

type Props = {
  ticker: string
  company: CompanyStatus | undefined
  tab: PageTab
  layout: Layout
  periodType: PeriodType
  judgments: JudgmentLookup
  onRunStarted: (run: Run) => void
}

/** One tab: its heading with the periods it shows, what is fixed on it, and its panels. */
export function TabContent({ ticker, company, tab, layout, periodType, judgments, onRunStarted }: Props) {
  const isPhone = useIsPhone()
  const panels =
    isPhone && tab.key === 'overview' ? phoneOrder(tab.panels, layout.defaults, isChart) : tab.panels
  const periods = periodWords(tab.key, tab.panels, periodType, layout.latest_periods)

  return (
    <>
      <div className="my-14 flex flex-wrap items-center justify-between gap-x-16 max-tablet:my-10">
        <h2 className="m-0 text-size-brand max-tablet:text-size-heading">{tab.label}</h2>
        {periods && <p className="m-0 text-size-note text-muted">{periods}</p>}
      </div>
      {tab.key === 'statements' && <JumpToStatement panels={panels} />}
      {tab.key === 'peers' && <PeersEditor ticker={ticker} />}
      <PanelGrid
        ticker={ticker}
        panels={panels}
        columns={layout.grid.columns}
        periodType={periodType}
        judgments={judgments}
        onRunStarted={onRunStarted}
      />
      {tab.key === 'overview' && company?.loaded_at && (
        <OverviewEnd company={company} onRunStarted={onRunStarted} />
      )}
    </>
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
