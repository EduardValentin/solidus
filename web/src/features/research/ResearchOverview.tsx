import { Link } from 'react-router'

import type { CompanyStatus } from '../../api/companies.ts'
import { useResearch } from '../../api/research.ts'
import type { Run } from '../../api/runs.ts'
import { linkStyle } from '../../ui/linkStyle.ts'
import { Notice } from '../../ui/Notice.tsx'
import { Spinner } from '../../ui/Spinner.tsx'
import { JudgmentLinks } from './JudgmentLinks.tsx'
import { ReportLinks } from './ReportLinks.tsx'
import { ResearchAction } from './ResearchAction.tsx'

type Props = {
  company: Pick<CompanyStatus, 'ticker' | 'name' | 'depth'>
  onStarted?: (run: Run) => void
}

/** What a company's research says at a glance, without its prose. */
export function ResearchOverview({ company, onStarted }: Props) {
  const { ticker, name, depth } = company
  const { data, error } = useResearch(ticker)
  const written = data?.items.some((item) => item.state !== 'missing') ?? false
  const researched = depth !== 'loaded'

  return (
    <section aria-label="Research" className="mt-20">
      <div className="mb-14 flex flex-wrap items-center justify-between gap-x-16">
        <h2 className="m-0 text-size-brand max-tablet:text-size-heading">{name ?? ticker} research</h2>
        {written && (
          <Link to={`/companies/${ticker}/research`} className={linkStyle}>
            Read research →
          </Link>
        )}
      </div>
      {!data ? (
        error ? (
          <Notice role="alert" tone="concern">
            The research could not be read: {error.message}
          </Notice>
        ) : (
          <Notice>
            <Spinner label="Loading research" />
          </Notice>
        )
      ) : researched && written ? (
        <div className="grid items-start gap-x-16 desktop:grid-cols-2">
          <ReportLinks ticker={ticker} items={data.items} />
          <JudgmentLinks ticker={ticker} items={data.items} />
        </div>
      ) : (
        <ResearchAction ticker={ticker} researched={researched} onStarted={onStarted} />
      )}
    </section>
  )
}
