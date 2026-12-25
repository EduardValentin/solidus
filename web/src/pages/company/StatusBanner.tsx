import type { CompanyStatus } from '../../api/companies.ts'
import type { Run } from '../../api/runs.ts'
import { JobBadge } from '../../ui/JobBadge.tsx'
import { CloseGapsAction } from './CloseGapsAction.tsx'
import { Gaps } from './Gaps.tsx'

const JOB_WORDS: Record<string, string> = {
  load_company: 'Loading',
  refresh_company: 'Refreshing',
  agent_run: 'Agent run',
}

/** What the owner should know before reading the panels; absent when there is nothing to say. */
export function StatusBanner({ company, onStarted }: { company: CompanyStatus; onStarted: (run: Run) => void }) {
  const { warning, waiting, jobs, gaps } = company
  const hasGaps = Boolean(gaps && (gaps.line_items.length > 0 || gaps.breakdowns.length > 0))
  if (!warning && !hasGaps && waiting.length === 0 && jobs.length === 0) return null

  return (
    <section
      aria-label="Status"
      className="mb-16 rounded-panel border border-border bg-panel px-20 py-12 text-size-note max-tablet:px-14"
    >
      <div aria-live="polite">
        <Gaps gaps={gaps} />
        {warning && <p className="my-4 text-watch">{warning}</p>}
        {waiting.map((sentence) => (
          <p key={sentence} className="my-4 text-muted">
            {sentence}
          </p>
        ))}
        {/* Last, so that the progress stands next to the buttons below. */}
        {jobs.map((job) => (
          <p key={job.id} className="my-4 flex flex-wrap items-center gap-6 text-muted">
            <JobBadge job={job} />
            {JOB_WORDS[job.kind] ?? job.kind}: {job.progress ?? (job.status === 'running' ? 'working' : 'waiting')}
          </p>
        ))}
      </div>
      <CloseGapsAction company={company} onStarted={onStarted} />
    </section>
  )
}
