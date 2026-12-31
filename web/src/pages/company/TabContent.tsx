import { useState } from 'react'
import { useLocation, useNavigate } from 'react-router'

import type { CompanyStatus } from '../../api/companies.ts'
import type { Run } from '../../api/runs.ts'
import type { JudgmentLookup } from '../../features/research/judgmentLookup.ts'
import { MarketOverview } from '../../features/market/MarketOverview.tsx'
import { ResearchOverview } from '../../features/research/ResearchOverview.tsx'
import { AskQuestion } from '../../features/thread/AskQuestion.tsx'
import { LatestQuestions } from '../../features/thread/LatestQuestions.tsx'
import type { PageTab } from '../../features/company/pageTabs.ts'
import { Dialog } from '../../ui/Dialog.tsx'
import { useIsPhone } from '../../ui/useIsPhone.ts'
import { NavList, NavTrigger } from '../../ui/NavList.tsx'
import { PanelGrid } from './PanelGrid.tsx'
import { PeersEditor } from './PeersEditor.tsx'

type Props = {
  ticker: string
  company: CompanyStatus | undefined
  tab: PageTab
  judgments: JudgmentLookup
  onRunStarted: (run: Run) => void
}

const subjectWords = (name: string) =>
  name.toLowerCase().split(/[^a-z0-9]+/).filter((word) => word && word !== 'and').sort().join(' ')

export function TabContent({ ticker, company, tab, judgments, onRunStarted }: Props) {
  const { hash, search } = useLocation()
  const statements = tab.key === 'statements' ? tab.panels : []
  const current = statements.find((panel) => hash === '#panel-' + panel.id) ?? statements[0]
  const phone = useIsPhone()
  const [picking, setPicking] = useState(false)
  const picker = phone && statements.length > 1
  const items = statements.map(({ id, title }) => ({
    key: String(id), label: title, to: { search, hash: 'panel-' + id },
  }))
  const first = tab.panels[0]
  const repeatsSubject = phone && !current && first && subjectWords(first.title) === subjectWords(tab.label)
  const panels = current ? [current] : tab.panels

  return (
    <div className="grid min-w-0 gap-4">
      {tab.key === 'overview' && company?.loaded_at && <MarketOverview ticker={ticker} />}
      {statements.length > 1 && !picker && (
        <NavList
          label="Statements"
          location="page"
          horizontal="compact"
          current={String(current.id)}
          items={items}
        />
      )}
      {picker && picking && (
        <Dialog open title="Statements" onClose={() => setPicking(false)}>
          <NavList
            label="Statements"
            location="page"
            current={String(current.id)}
            onChoose={() => setPicking(false)}
            items={items}
          />
        </Dialog>
      )}
      <PanelGrid
        ticker={ticker}
        panels={panels}
        hideFirstTitle={repeatsSubject}
        heading={picker && current ? (
          <NavTrigger current={current.title} open={picking} onOpen={() => setPicking(true)} />
        ) : undefined}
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
