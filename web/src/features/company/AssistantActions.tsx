import { BookOpen, ChartNoAxesCombined, type LucideIcon } from 'lucide-react'
import type { ReactNode } from 'react'

import { ApiError } from '../../api/client.ts'
import { useCompany } from '../../api/companies.ts'
import { useProjection } from '../../api/projections.ts'
import { ReadFailure } from '../../ui/ReadState.tsx'
import { Skeleton } from '../../ui/State.tsx'
import { ProposeAction } from '../projection/ProposeAction.tsx'
import { VerdictAction } from '../projection/VerdictAction.tsx'
import { JudgeAgainDialog } from '../research/JudgeAgainDialog.tsx'
import { ResearchAction } from '../research/ResearchAction.tsx'
import { standardJudgments } from '../research/standardJudgments.ts'
import { useTitledResearch } from '../research/useTitledResearch.ts'
import { useFollowRun } from './workspace.ts'

export function AssistantActions({ ticker }: { ticker: string }) {
  const { data: company } = useCompany(ticker)
  if (!company?.loaded_at) return <p>Load the company to start research.</p>
  return <Actions ticker={ticker} researched={company.depth !== 'loaded'} />
}

function Actions({ ticker, researched }: { ticker: string; researched: boolean }) {
  const follow = useFollowRun()
  const research = useTitledResearch(ticker)
  const projection = useProjection(ticker)
  const missing = projection.error instanceof ApiError && projection.error.status === 404
  return (
    <div className="divide-y divide-rule">
      <Group title="Company research" icon={BookOpen}>
        <ResearchAction ticker={ticker} researched={researched} onStarted={follow} />
        {researched && research.items && standardJudgments(research.items).length > 0 && (
          <JudgeAgainDialog ticker={ticker} items={research.items} onStarted={follow} />
        )}
        {research.error && <ReadFailure error={research.error} onRetry={research.refetch} />}
      </Group>
      <Group title="Returns and valuation" icon={ChartNoAxesCombined}>
        {projection.isPending && <Skeleton label="Loading projection" />}
        {(projection.data || missing) && <ProposeAction ticker={ticker} offer={missing ? 'first' : 'again'} />}
        {projection.data && <VerdictAction ticker={ticker} state={projection.data.state} />}
        {!missing && projection.error && <ReadFailure error={projection.error} onRetry={projection.refetch} />}
      </Group>
    </div>
  )
}

function Group({ title, icon: Icon, children }: { title: string; icon: LucideIcon; children: ReactNode }) {
  return (
    <section className="grid gap-4 py-6 first:pt-1">
      <h3 className="flex items-center gap-2 font-semibold">
        <Icon size={18} aria-hidden className="text-accent" />{title}
      </h3>
      <div className="flex flex-wrap gap-3">{children}</div>
    </section>
  )
}
