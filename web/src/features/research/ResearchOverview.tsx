import { ArrowRight } from 'lucide-react'

import type { CompanyStatus } from '../../api/companies.ts'
import { useResearch } from '../../api/research.ts'
import type { Run } from '../../api/runs.ts'
import { ButtonLink } from '../../ui/Button.tsx'
import { Notice } from '../../ui/Notice.tsx'
import { Panel } from '../../ui/Panel.tsx'
import { Skeleton } from '../../ui/State.tsx'
import { JudgmentLinks } from './JudgmentLinks.tsx'
import { ReportLinks } from './ReportLinks.tsx'
import { ResearchAction } from './ResearchAction.tsx'

type Props = {
  company: Pick<CompanyStatus, 'ticker' | 'name' | 'depth'>
  onStarted?: (run: Run) => void
}

/** What a company's research says at a glance, without its prose. */
export function ResearchOverview({ company, onStarted }: Props) {
  const { ticker, depth } = company
  const { data, error } = useResearch(ticker)
  const written = data?.items.some((item) => item.state !== 'missing') ?? false
  const researched = depth !== 'loaded'

  return (
    <section aria-label="Research" className="mt-4 min-w-0">
      {data && researched && written ? (
        <div className="grid items-start gap-4 large:grid-cols-2">
          <ReportLinks ticker={ticker} items={data.items} />
          <JudgmentLinks ticker={ticker} items={data.items} />
        </div>
      ) : (
        <Panel
          title="Research"
          actions={
            written && (
              <ButtonLink to={`/companies/${ticker}/research`} variant="plain" trailing={ArrowRight}>
                Read research
              </ButtonLink>
            )
          }
        >
          {data ? (
            <ResearchAction ticker={ticker} researched={false} onStarted={onStarted} />
          ) : error ? (
            <Notice role="alert" tone="concern">
              The research could not be read: {error.message}
            </Notice>
          ) : (
            <Skeleton label="Loading research" />
          )}
        </Panel>
      )}
    </section>
  )
}
