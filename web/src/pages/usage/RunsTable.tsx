import { useEffect, useRef, useState } from 'react'

import { RUNS_PER_PAGE, useRereadUsage, useUsage, type UsageRun } from '../../api/usage.ts'
import { Badge, type Tone } from '../../ui/Badge.tsx'
import { Button } from '../../ui/Button.tsx'
import { Notice } from '../../ui/Notice.tsx'
import { Spinner } from '../../ui/Spinner.tsx'
import { runTime } from '../../ui/format.ts'
import { TOKEN_COLUMNS, UsageGroup, UsageTable } from './UsageTable.tsx'

const OUTCOMES: Record<UsageRun['status'], { tone: Tone; symbol: string }> = {
  queued: { tone: 'info', symbol: '◷' },
  running: { tone: 'info', symbol: '▶' },
  completed: { tone: 'fine', symbol: '✓' },
  failed: { tone: 'concern', symbol: '×' },
  cancelled: { tone: 'watch', symbol: '■' },
  budget_reached: { tone: 'watch', symbol: '⊣' },
}

const HEADINGS = ['Company', 'Kind of work', 'When', 'Outcome']
const COLUMNS = HEADINGS.length + TOKEN_COLUMNS + 1

export function RunsTable({ company, note }: { company: string | null; note: string }) {
  const [pages, setPages] = useState(1)
  const last = useUsage(company, (pages - 1) * RUNS_PER_PAGE)
  const more = last.data?.more ?? pages > 1
  const region = useRef<HTMLDivElement>(null)
  const reread = useRereadUsage(company)

  function showOlder() {
    if (!last.data) return
    reread()
    setPages(pages + 1)
  }

  useEffect(() => {
    // The button that had focus is gone with the last page.
    if (pages > 1 && !more && document.activeElement === document.body) region.current?.focus()
  }, [pages, more])

  return (
    <>
      <UsageTable title="Runs" note={note} headings={HEADINGS} regionRef={region}>
        {Array.from({ length: pages }, (_, page) => (
          <RunsPage key={page} company={company} offset={page * RUNS_PER_PAGE} />
        ))}
      </UsageTable>
      {more && (
        <Button onClick={showOlder}>Show older runs</Button>
      )}
    </>
  )
}

function RunsPage({ company, offset }: { company: string | null; offset: number }) {
  const { data, error, refetch } = useUsage(company, offset)

  if (data)
    return data.runs.map((run) => (
      <UsageGroup
        key={run.run_id}
        name={run.company}
        cells={[
          run.work,
          <time dateTime={run.ran_at}>{runTime(run.ran_at)}</time>,
          <Badge {...OUTCOMES[run.status]}>{run.status_label}</Badge>,
        ]}
        usage={run.usage}
        estimatedUsd={run.estimated_usd}
      />
    ))
  return (
    <tbody>
      <tr>
        <td colSpan={COLUMNS} className="p-10 text-left">
          {error ? (
            <Notice role="alert" tone="concern">
              <p className="mb-8">The older runs could not be read: {error.message}</p>
              <Button onClick={() => refetch()}>Try again</Button>
            </Notice>
          ) : (
            <Spinner label="Loading older runs" />
          )}
        </td>
      </tr>
    </tbody>
  )
}
