import type { CompanyStatus } from '../../api/companies.ts'
import { JobBadge } from '../../ui/JobBadge.tsx'

const JOB_WORDS: Record<string, string> = {
  load_company: 'Loading',
  refresh_company: 'Refreshing',
  agent_run: 'Agent run',
}

/** What the owner should know before reading the panels; absent when there is nothing to say. */
export function StatusBanner({ company }: { company: CompanyStatus }) {
  const { warning, waiting, jobs, year_end_changes } = company
  if (!warning && waiting.length === 0 && jobs.length === 0 && year_end_changes.length === 0) return null

  return (
    <section
      aria-label="Status"
      aria-live="polite"
      className="mb-16 rounded-panel border border-border bg-panel px-20 py-12 text-size-note max-tablet:px-14"
    >
      {warning && <p className="my-4 text-watch">{warning}</p>}
      {[...year_end_changes, ...waiting].map((sentence) => (
        <p key={sentence} className="my-4 text-muted">
          {sentence}
        </p>
      ))}
      {/* Last, so that the progress stands next to what follows. */}
      {jobs.map((job) => (
        <p key={job.id} className="my-4 flex flex-wrap items-center gap-6 text-muted">
          <JobBadge job={job} />
          {JOB_WORDS[job.kind] ?? job.kind}: {job.progress ?? (job.status === 'running' ? 'working' : 'waiting')}
        </p>
      ))}
    </section>
  )
}
