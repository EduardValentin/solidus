import type { CompanyStatus } from '../../api/companies.ts'
import { Status } from '../../ui/Status.tsx'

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
    <section aria-label="Status" aria-live="polite" className="grid gap-2 text-control">
      {warning && <p className="text-warn">{warning}</p>}
      {[...year_end_changes, ...waiting].map((sentence) => (
        <p key={sentence} className="text-secondary">
          {sentence}
        </p>
      ))}
      {/* Last, so that the progress stands next to what follows. */}
      {jobs.map((job) => (
        <p key={job.id} className="flex flex-wrap items-center gap-2 text-secondary">
          <Status status={job.status === 'running' ? 'running' : 'waiting'} />
          {JOB_WORDS[job.kind] ?? job.kind}: {job.progress ?? (job.status === 'running' ? 'working' : 'waiting')}
        </p>
      ))}
    </section>
  )
}
