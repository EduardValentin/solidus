import { Text } from '../../ui/Text.tsx'
import { ChartNoAxesColumn, ChevronRight } from 'lucide-react'
import { useRef } from 'react'
import { useSearchParams } from 'react-router'

import { useRuns, type Run } from '../../api/runs.ts'
import { namedRunId } from '../../features/runs/namedRunId.ts'
import { RunBadge } from '../../features/runs/RunBadge.tsx'
import { kindName } from '../../features/runs/runTitle.ts'
import { Button, ButtonLink } from '../../ui/Button.tsx'
import { dollars, runTime } from '../../ui/format.ts'
import { RowTable, type Columns, type Row } from '../../ui/RowTable.tsx'
import { Notice } from '../../ui/Notice.tsx'
import { Page } from '../../ui/Page.tsx'
import { Skeleton, State } from '../../ui/State.tsx'
import { useReturnFocus } from '../../ui/useReturnFocus.ts'
import { RunPage } from './RunPage.tsx'

/** The list of runs, or the one run its address names. */
export function RunsPage() {
  const [params] = useSearchParams()
  const named = namedRunId(params)
  return named === undefined ? <RunList /> : <RunPage key={named} runId={named} />
}

type Cell = 'company' | 'kind' | 'outcome' | 'created' | 'estimate' | 'open'

const COLUMNS: Columns<Cell> = [
  { key: 'company', head: 'Company', share: 2, stacked: 'title' },
  { key: 'kind', head: 'Run', share: 3, stacked: 'beside' },
  { key: 'outcome', head: 'Outcome', share: 3, stacked: 'end' },
  { key: 'created', head: 'Created', share: 3, stacked: 'below' },
  { key: 'estimate', head: 'Estimate', align: 'end', stacked: 'belowEnd' },
  { key: 'open', head: 'Open', unseenHead: true, stacked: 'none' },
]

const href = (runId: string | number) => `/runs?run=${runId}`

const row = (run: Run): Row<Cell> => ({
  key: String(run.id),
  to: href(run.id),
  cells: {
    company: <Text kind="strong">{run.company}</Text>,
    kind: kindName(run.kind),
    outcome: <RunBadge run={run} />,
    created: <time dateTime={run.created_at}>{runTime(run.created_at)}</time>,
    estimate: <span className="tabular-nums">{dollars(run.estimated_usd)}</span>,
    open: <ChevronRight size={18} aria-hidden className="text-quiet" />,
  },
})

/** Every run, newest first. */
function RunList() {
  const { data: runs, error, refetch, hasNextPage, fetchNextPage, isFetchingNextPage } = useRuns()
  const remember = useReturnFocus('runs', runs !== undefined)
  const list = useRef<HTMLDivElement>(null)

  const older = async () => {
    const { hasNextPage: more } = await fetchNextPage()
    // The button that was pressed has gone with the last page.
    if (!more) list.current?.focus()
  }

  return (
    <Page
      title="Runs"
      actions={
        <ButtonLink to="/usage" icon={ChartNoAxesColumn}>
          Usage
        </ButtonLink>
      }
    >
      {error && (
        <Notice tone="loss" action={<Button onClick={() => void refetch()}>Try again</Button>}>
          The runs could not be read: {error.message}
        </Notice>
      )}
      {!runs && !error && <Skeleton label="Loading runs" lines={6} />}
      {runs?.length === 0 && <State kind="empty">No agent run yet.</State>}
      {runs && runs.length > 0 && (
        <div ref={list} tabIndex={-1} className="min-w-0">
          <RowTable
            label="Newest first"
            columns={COLUMNS}
            rows={runs.map(row)}
            onFollow={(key) => remember(href(key))}
          />
        </div>
      )}
      {hasNextPage && (
        <div className="flex justify-center">
          <Button pending={isFetchingNextPage} onClick={() => void older()}>
            Show older runs
          </Button>
        </div>
      )}
    </Page>
  )
}
