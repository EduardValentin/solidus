import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router'

import { useRereadUsage, useUsagePages, type UsageRun } from '../../api/usage.ts'
import { RunBadge } from '../../features/runs/RunBadge.tsx'
import { workName } from '../../features/runs/runTitle.ts'
import { Button } from '../../ui/Button.tsx'
import { DataTable } from '../../ui/DataTable.tsx'
import { runTime } from '../../ui/format.ts'
import { Notice } from '../../ui/Notice.tsx'
import { Panel } from '../../ui/Panel.tsx'
import { Skeleton } from '../../ui/State.tsx'
import { PRICE_COLUMN, usageRow } from './usageRows.tsx'

const COLUMNS = [
  PRICE_COLUMN,
  { key: 'work', label: 'Kind of work', kind: 'words' as const },
  { key: 'when', label: 'When' },
  { key: 'outcome', label: 'Outcome' },
]

const row = (run: UsageRun) =>
  usageRow({
    key: String(run.run_id),
    label: (
      <Link to={`/runs?run=${run.run_id}`} className="hit rounded-control text-accent">
        {run.company}
      </Link>
    ),
    of: `run ${run.run_id}, ${run.company}`,
    cells: {
      work: workName(run.work),
      when: <time dateTime={run.ran_at}>{runTime(run.ran_at)}</time>,
      outcome: <RunBadge run={run} />,
    },
    usage: run.usage,
    estimatedUsd: run.estimated_usd,
  })

export function RunsTable({ company }: { company: string | null }) {
  const [pages, setPages] = useState(1)
  const shown = useUsagePages(company, pages)
  const last = shown.at(-1)!
  const more = last.data?.more ?? pages > 1
  const table = useRef<HTMLDivElement>(null)
  const reread = useRereadUsage(company)
  // A run that started between two reads stands on both pages.
  const runs = new Map(shown.flatMap((page) => page.data?.runs ?? []).map((run) => [run.run_id, run]))

  function showOlder() {
    if (!last.data) return
    reread()
    setPages(pages + 1)
  }

  useEffect(() => {
    // The button that had focus is gone with the last page.
    if (pages > 1 && !more && document.activeElement === document.body) {
      table.current?.querySelector<HTMLElement>('[role="region"]')?.focus()
    }
  }, [pages, more])

  return (
    <>
      <div ref={table} className="min-w-0">
        <Panel title="Runs" inset="flush">
          <DataTable caption="Runs, newest first" unit="Company" columns={COLUMNS} rows={[...runs.values()].map(row)} />
        </Panel>
      </div>
      {last.error ? (
        <Notice tone="loss" action={<Button onClick={() => void last.refetch()}>Try again</Button>}>
          The older runs could not be read: {last.error.message}
        </Notice>
      ) : (
        !last.data && <Skeleton label="Loading older runs" />
      )}
      {more && (
        <div className="flex justify-center">
          <Button onClick={showOlder}>Show older runs</Button>
        </div>
      )}
    </>
  )
}
