import { Link, useSearchParams } from 'react-router'

import { RUNS_PAGE, useRun, useRuns, type Run } from '../../api/runs.ts'
import { PageHeading } from '../../app/PageHeading.tsx'
import { namedRunId } from '../../features/runs/namedRunId.ts'
import { Button } from '../../ui/Button.tsx'
import { linkStyle } from '../../ui/linkStyle.ts'
import { Notice } from '../../ui/Notice.tsx'
import { Spinner } from '../../ui/Spinner.tsx'
import { RunEntry } from './RunEntry.tsx'

export function RunsPage() {
  return (
    <div className="mx-auto max-w-reading">
      <div className="flex flex-wrap items-center justify-between gap-9">
        <PageHeading title="Agent runs" />
        <Link to="/usage" className={linkStyle}>
          Usage
        </Link>
      </div>
      <RunList />
    </div>
  )
}

/** The runs, newest first. The one the address names stands above them when the first page lacks it. */
function RunList() {
  const [params] = useSearchParams()
  const named = namedRunId(params)
  const { data: runs, error, refetch, hasNextPage, fetchNextPage, isFetchingNextPage } = useRuns()
  const above = named !== undefined && runs && !runs.slice(0, RUNS_PAGE).some((run) => run.id === named)
  const aboveRun = useRun(above ? named : undefined)

  if (!runs) {
    return error ? (
      <Failure error={error} retry={refetch} />
    ) : (
      <Notice>
        <Spinner label="Loading runs" />
      </Notice>
    )
  }

  const entries: Run[] = above
    ? [...(aboveRun.data ? [aboveRun.data] : []), ...runs.filter((run) => run.id !== named)]
    : runs

  return (
    <>
      {above && aboveRun.error && (
        <Notice role="alert" tone="concern">
          {aboveRun.error.message}
        </Notice>
      )}
      {entries.length === 0 && <Notice>No agent run yet.</Notice>}
      {entries.map((run) => (
        <RunEntry key={run.id} run={run} named={run.id === named} />
      ))}
      {error && <Failure error={error} retry={refetch} />}
      {hasNextPage && (
        <Button
          aria-disabled={isFetchingNextPage}
          className="aria-disabled:cursor-default aria-disabled:text-muted"
          onClick={() => isFetchingNextPage || fetchNextPage()}
        >
          Show older runs
        </Button>
      )}
    </>
  )
}

function Failure({ error, retry }: { error: Error; retry: () => void }) {
  return (
    <Notice role="alert" tone="concern">
      <p className="mb-8">The runs could not be read: {error.message}</p>
      <Button onClick={() => retry()}>Try again</Button>
    </Notice>
  )
}
