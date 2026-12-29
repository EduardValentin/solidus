import type { ReactNode } from 'react'
import { useLocation, useNavigate } from 'react-router'

import type { CompanyStatus } from '../../api/companies.ts'
import type { PeriodType } from '../../api/panels.ts'
import type { Run } from '../../api/runs.ts'
import type { JudgmentLookup } from '../../features/research/judgmentLookup.ts'
import { MarketOverview } from '../../features/market/MarketOverview.tsx'
import { ResearchOverview } from '../../features/research/ResearchOverview.tsx'
import { AskQuestion } from '../../features/thread/AskQuestion.tsx'
import { LatestQuestions } from '../../features/thread/LatestQuestions.tsx'
import type { PageTab } from '../../features/company/pageTabs.ts'
import { NavList } from '../../ui/NavList.tsx'
import { PanelGrid } from './PanelGrid.tsx'
import { PeersEditor } from './PeersEditor.tsx'

type Props = {
  ticker: string
  company: CompanyStatus | undefined
  financialControls?: ReactNode
  tab: PageTab
  periodType: PeriodType
  judgments: JudgmentLookup
  onRunStarted: (run: Run) => void
}

export function TabContent({ ticker, company, tab, financialControls, periodType, judgments, onRunStarted }: Props) {
  const { hash, search } = useLocation()
  const statements = tab.key === 'statements' ? tab.panels : []
  const current = statements.find((panel) => hash === '#panel-' + panel.id) ?? statements[0]
  const panels = current ? [current] : tab.panels

  return (
    <div className="grid min-w-0 gap-4">
      {tab.key === 'overview' && company?.loaded_at && <MarketOverview ticker={ticker} />}
      {financialControls && (
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-section font-semibold">Financials</h2>
          {financialControls}
        </div>
      )}
      {statements.length > 1 && (
        <NavList
          label="Statements"
          location="page"
          horizontal="compact"
          current={String(current.id)}
          items={statements.map(({ id, title }) => ({
            key: String(id), label: title, to: { search, hash: 'panel-' + id },
          }))}
        />
      )}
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
    <div className="mt-4 grid min-w-0 items-start gap-6 border-t border-rule pt-5 large:grid-cols-2 large:gap-10">
      <ResearchOverview company={company} onStarted={onRunStarted} />
      <div className="grid min-w-0 gap-3">
        <LatestQuestions ticker={ticker} />
        <AskQuestion ticker={ticker} onSent={toQuestion} />
      </div>
    </div>
  )
}
