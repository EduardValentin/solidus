import { ArrowRight } from 'lucide-react'

import type { CompanyStatus } from '../../api/companies.ts'
import { useResearch } from '../../api/research.ts'
import type { Run } from '../../api/runs.ts'
import { ButtonLink } from '../../ui/Button.tsx'
import { Panel } from '../../ui/Panel.tsx'
import { ReadFailure } from '../../ui/ReadState.tsx'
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
  const { data, error, refetch } = useResearch(ticker)
  const written = data?.items.some((item) => item.state !== 'missing') ?? false
  const researched = depth !== 'loaded'

  return (
    <section aria-label="Research" className="min-w-0">
      {data && researched && written ? (
        <div className="grid items-start gap-4">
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
            <div className="grid justify-items-start gap-4">
              <p className="max-w-prose text-control text-secondary">
                Review the business, its financial performance and the risks behind the numbers.
              </p>
              <ResearchAction ticker={ticker} researched={false} onStarted={onStarted} />
            </div>
          ) : error ? (
            <ReadFailure what="The research" error={error} onRetry={refetch} />
          ) : (
            <Skeleton label="Loading research" />
          )}
        </Panel>
      )}
    </section>
  )
}
