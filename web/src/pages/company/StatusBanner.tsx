import type { CompanyStatus } from '../../api/companies.ts'
import type { Run } from '../../api/runs.ts'
import { Badge } from '../../ui/Badge.tsx'
import { JobBadge } from '../../ui/JobBadge.tsx'
import { CloseGapsAction } from './CloseGapsAction.tsx'

const JOB_WORDS: Record<string, string> = {
  load_company: 'Loading',
  refresh_company: 'Refreshing',
  agent_run: 'Agent run',
}

/** What the owner should know before reading the panels; absent when there is nothing to say. */
export function StatusBanner({ company, onStarted }: { company: CompanyStatus; onStarted: (run: Run) => void }) {
  const { warning, waiting, jobs, gaps } = company
  const missing = gapSentences(gaps)
  const sentences = [...missing, ...waiting]
  if (!warning && sentences.length === 0 && jobs.length === 0) return null

  return (
    <section
      aria-label="Status"
      className="mb-16 rounded-panel border border-border bg-panel px-20 py-12 text-size-note max-tablet:px-14"
    >
      <div aria-live="polite">
        {missing.length > 0 && (
          <Badge tone="watch" symbol="△">
            Gaps
          </Badge>
        )}
        {warning && <p className="my-4 text-watch">{warning}</p>}
        {sentences.map((sentence) => (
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

/** Consecutive years as one range, such as `FY2017 – FY2019, FY2026`. */
function yearRanges(years: number[]) {
  const ranges: [number, number][] = []
  for (const year of years) {
    const last = ranges.at(-1)
    if (last?.[1] === year - 1) last[1] = year
    else ranges.push([year, year])
  }
  return ranges.map(([from, to]) => (from === to ? `FY${from}` : `FY${from} – FY${to}`)).join(', ')
}

function gapSentences(gaps: CompanyStatus['gaps']) {
  if (!gaps) return []
  const lines = gaps.line_items.map(({ line_item, problem, fiscal_years }) => {
    const years = yearRanges(fiscal_years)
    return `Gap in ${line_item.replaceAll('_', ' ')}: ${problem}${years && ` (${years})`}`
  })
  return [...lines, ...gaps.breakdowns.map((kind) => `Gap: no revenue breakdown by ${kind}`)]
}
