import type { CompanyStatus } from '../../api/companies.ts'
import { Badge } from '../../ui/Badge.tsx'
import { JobBadge } from '../../ui/JobBadge.tsx'

/** What the owner should know before reading the panels; absent when there is nothing to say. */
export function StatusBanner({ company }: { company: CompanyStatus }) {
  const { warning, waiting, jobs, gaps } = company
  const missing = gapSentences(gaps)
  const sentences = [...missing, ...waiting]
  if (!warning && sentences.length === 0 && jobs.length === 0) return null

  return (
    <section
      aria-label="Status"
      aria-live="polite"
      className="mb-16 rounded-panel border border-border bg-panel px-20 py-12 text-size-note max-tablet:px-14"
    >
      {missing.length > 0 && (
        <Badge tone="watch" symbol="△">
          Gaps
        </Badge>
      )}
      {warning && <p className="my-4 text-watch">{warning}</p>}
      {jobs.map((job) => (
        <p key={job.id} className="my-4 flex flex-wrap items-center gap-6 text-muted">
          <JobBadge job={job} />
          {job.kind === 'refresh' ? `Refreshing: ${job.progress ?? 'waiting'}` : (job.progress ?? job.kind)}
        </p>
      ))}
      {sentences.map((sentence) => (
        <p key={sentence} className="my-4 text-muted">
          {sentence}
        </p>
      ))}
    </section>
  )
}

function gapSentences(gaps: CompanyStatus['gaps']) {
  if (!gaps) return []
  const lines = gaps.line_items.map(({ line_item, problem, fiscal_years }) => {
    const years = fiscal_years.map((year) => `FY${year}`).join(', ')
    return `Gap in ${line_item.replaceAll('_', ' ')}: ${problem}${years && ` (${years})`}`
  })
  return [...lines, ...gaps.breakdowns.map((kind) => `Gap: no revenue breakdown by ${kind}`)]
}
