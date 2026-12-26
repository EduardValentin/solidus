import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router'

import { useProjections, type CaseName, type ProjectionFilters, type ProjectionList } from '../../api/projections.ts'
import { CASES } from '../../features/projection/cases.ts'
import { ProjectionState } from '../../features/projection/ProjectionState.tsx'
import { Button } from '../../ui/Button.tsx'
import { DataTable } from '../../ui/DataTable.tsx'
import { signedPercent } from '../../ui/format.ts'
import { Notice } from '../../ui/Notice.tsx'
import { Page } from '../../ui/Page.tsx'
import { Panel } from '../../ui/Panel.tsx'
import { Skeleton, State } from '../../ui/State.tsx'
import { Status } from '../../ui/Status.tsx'
import { useDebounced } from '../../ui/useDebounced.ts'
import { VisuallyHidden } from '../../ui/VisuallyHidden.tsx'
import { ProjectionFilterBar, TRACKING, type Filter } from './ProjectionFilterBar.tsx'

const TYPING_PAUSE_MS = 300

type Listed = ProjectionList['projections'][number]

export function ProjectionsPage() {
  const [filter, setFilter] = useState<Filter>({ text: '', shown: 'base', status: '', least: '' })
  const query = useDebounced(filter.text, TYPING_PAUSE_MS).trim()
  const least = useDebounced(filter.least, TYPING_PAUSE_MS).trim()
  const minimum = least === '' ? NaN : Number(least)

  return (
    <Page title="Projections">
      <ProjectionFilterBar filter={filter} onChange={setFilter} />
      <Results
        shown={filter.shown}
        filters={{
          query: query || undefined,
          case: filter.shown,
          status: filter.status || undefined,
          min_return_pct: Number.isFinite(minimum) ? minimum : undefined,
        }}
      />
    </Page>
  )
}

function Results({ filters, shown }: { filters: ProjectionFilters; shown: CaseName }) {
  const { data, error, refetch, hasNextPage, fetchNextPage, isPlaceholderData } = useProjections(filters)
  const results = useRef<HTMLDivElement>(null)
  const askedForMore = useRef(false)
  const rows = data?.pages.flatMap((page) => page.projections) ?? []
  const total = data?.pages.at(-1)?.total
  const filtered = Boolean(filters.query || filters.status || filters.min_return_pct !== undefined)

  useEffect(() => {
    // The button that had focus is gone with the last page.
    if (askedForMore.current && !hasNextPage && document.activeElement === document.body) results.current?.focus()
  }, [hasNextPage, rows.length])

  return (
    <div ref={results} tabIndex={-1} className="grid min-w-0 gap-3 focus:outline-none">
      <VisuallyHidden>
        <span role="status">{total === undefined ? '' : total === 1 ? '1 projection' : `${total} projections`}</span>
      </VisuallyHidden>
      {rows.length > 0 ? (
        <Projections rows={rows} shown={shown} />
      ) : (
        data &&
        !isPlaceholderData && (
          <State kind={filtered ? 'unmatched' : 'empty'}>
            {filtered ? 'No projection matches these filters.' : 'No projection yet.'}
          </State>
        )
      )}
      {error ? (
        <Notice
          tone="loss"
          action={<Button onClick={() => void (hasNextPage ? fetchNextPage() : refetch())}>Try again</Button>}
        >
          The projections could not be read: {error.message}
        </Notice>
      ) : (
        (!data || (rows.length === 0 && isPlaceholderData)) && <Skeleton label="Loading projections" lines={6} />
      )}
      {rows.length > 0 && hasNextPage && (
        <div className="flex justify-center">
          <Button
            onClick={() => {
              askedForMore.current = true
              void fetchNextPage()
            }}
          >
            Show more
          </Button>
        </div>
      )}
    </div>
  )
}

function Projections({ rows, shown }: { rows: Listed[]; shown: CaseName }) {
  const chosen = CASES.find((each) => each.value === shown)!.label

  return (
    <Panel title={`${chosen} case`} inset="flush">
      <DataTable
        caption="Projections"
        unit="Company"
        columns={[
          { key: 'return', label: `${chosen} return` },
          { key: 'state', label: 'State', kind: 'words' },
          ...TRACKING.map((status) => ({ key: status, label: <Status status={status} /> })),
        ]}
        rows={rows.map((row) => {
          const found = row.cases.find((each) => each.case === shown)
          const yearly = found?.yearly_return_pct ?? null
          return {
            key: row.company,
            label: (
              <span className="grid">
                <Link
                  to={`/companies/${encodeURIComponent(row.company)}/projection`}
                  className="rounded-control text-accent"
                >
                  {row.company}
                </Link>
                <span className="truncate text-caption font-normal text-quiet">{row.name}</span>
              </span>
            ),
            values: {
              return: yearly === null ? null : signedPercent(yearly),
              state: <ProjectionState state={row.state} settledAt={row.settled_at} />,
              ...(found?.counts ?? { ahead: null, on_track: null, behind: null, no_data: null }),
            },
          }
        })}
      />
    </Panel>
  )
}
