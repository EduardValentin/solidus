import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router'

import { useProjections, type CaseName, type ProjectionFilters, type ProjectionList } from '../../api/projections.ts'
import { PageHeading } from '../../app/PageHeading.tsx'
import { ProjectionState } from '../../features/projection/ProjectionState.tsx'
import { CELL, ROW_HEADING, ScrollRegion } from '../../panels/frame/tableParts.tsx'
import { boxStyle } from '../../ui/boxStyle.ts'
import { Button } from '../../ui/Button.tsx'
import { signedPercent } from '../../ui/format.ts'
import { linkButtonStyle } from '../../ui/linkButtonStyle.ts'
import { linkStyle } from '../../ui/linkStyle.ts'
import { Notice } from '../../ui/Notice.tsx'
import { Select } from '../../ui/Select.tsx'
import { Spinner } from '../../ui/Spinner.tsx'
import { StatusMarker, type TrackingStatusName } from '../../ui/StatusMarker.tsx'
import { TextField } from '../../ui/TextField.tsx'
import { useDebounced } from '../../ui/useDebounced.ts'
import { VisuallyHidden } from '../../ui/VisuallyHidden.tsx'

const CASES: { value: CaseName; label: string }[] = [
  { value: 'bull', label: 'Bull' },
  { value: 'base', label: 'Base' },
  { value: 'bear', label: 'Bear' },
]

const STATUSES: { value: TrackingStatusName; label: string }[] = [
  { value: 'ahead', label: 'Ahead' },
  { value: 'on_track', label: 'On track' },
  { value: 'behind', label: 'Behind' },
  { value: 'no_data', label: 'No data' },
]

const TYPING_PAUSE_MS = 300

type Listed = ProjectionList['projections'][number]

export function ProjectionsPage() {
  const [query, setQuery] = useState('')
  const [shown, setShown] = useState<CaseName>('base')
  const [status, setStatus] = useState('')
  const [least, setLeast] = useState('')
  const settledQuery = useDebounced(query, TYPING_PAUSE_MS).trim()
  const settledLeast = useDebounced(least, TYPING_PAUSE_MS).trim()
  const minimum = settledLeast === '' ? NaN : Number(settledLeast)

  const filters: ProjectionFilters = {
    query: settledQuery || undefined,
    case: shown,
    status: status || undefined,
    min_return_pct: Number.isFinite(minimum) ? minimum : undefined,
  }

  return (
    <div className="mx-auto max-w-reading">
      <PageHeading
        title="Projections"
        action={
          <Link to="/" className={linkButtonStyle}>
            Companies
          </Link>
        }
      />
      <div role="search" className="mb-20 flex flex-wrap items-center gap-16">
        <TextField
          label="Company"
          hideLabel
          type="search"
          placeholder="Company"
          value={query}
          onChange={(event) => setQuery(event.target.value)}
        />
        <Select label="Case" value={shown} onChange={(event) => setShown(event.target.value as CaseName)}>
          {CASES.map((each) => (
            <option key={each.value} value={each.value}>
              {each.label}
            </option>
          ))}
        </Select>
        <Select label="Tracking" value={status} onChange={(event) => setStatus(event.target.value)}>
          <option value="">All</option>
          {STATUSES.map((each) => (
            <option key={each.value} value={each.value}>
              {each.label}
            </option>
          ))}
        </Select>
        <TextField
          label="Return at least (%)"
          inputMode="decimal"
          placeholder="Any"
          className="w-number"
          value={least}
          onChange={(event) => setLeast(event.target.value)}
        />
      </div>
      <Results filters={filters} shown={shown} />
    </div>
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
    <div ref={results} tabIndex={-1} className="focus:outline-none">
      <VisuallyHidden>
        <span role="status">{total === undefined ? '' : total === 1 ? '1 projection' : `${total} projections`}</span>
      </VisuallyHidden>
      {rows.length > 0 ? (
        <section className={boxStyle}>
          <h2 className="mt-0">{CASES.find((each) => each.value === shown)!.label} case</h2>
          <Table rows={rows} shown={shown} />
          {hasNextPage && (
            <Button
              onClick={() => {
                askedForMore.current = true
                fetchNextPage()
              }}
            >
              Show more
            </Button>
          )}
        </section>
      ) : (
        data &&
        !isPlaceholderData && (
          <Notice>{filtered ? 'No projection matches these filters.' : 'No projection yet.'}</Notice>
        )
      )}
      {error ? (
        <Notice role="alert" tone="concern">
          <p className="mb-8">The projections could not be read: {error.message}</p>
          <Button onClick={() => (hasNextPage ? fetchNextPage() : refetch())}>Try again</Button>
        </Notice>
      ) : (
        (!data || (rows.length === 0 && isPlaceholderData)) && (
          <Notice>
            <Spinner label="Loading projections" />
          </Notice>
        )
      )}
    </div>
  )
}

function Table({ rows, shown }: { rows: Listed[]; shown: CaseName }) {
  return (
    <ScrollRegion label="Projections">
      <thead className="text-muted">
        <tr>
          <th scope="col" className={ROW_HEADING}>
            Company
          </th>
          <th scope="col" className={`${CELL} font-label`}>
            State
          </th>
          {CASES.map((each) => (
            <th key={each.value} scope="col" className={`${CELL} font-label`}>
              {each.label}
            </th>
          ))}
          {STATUSES.map((each) => (
            <th key={each.value} scope="col" className={CELL}>
              <StatusMarker status={each.value} />
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {rows.map((row) => (
          <Row key={row.company} row={row} shown={shown} />
        ))}
      </tbody>
    </ScrollRegion>
  )
}

function Row({ row, shown }: { row: Listed; shown: CaseName }) {
  const found = (name: CaseName) => row.cases.find((each) => each.case === name)
  const counts = found(shown)?.counts

  return (
    <tr>
      <th scope="row" className={ROW_HEADING}>
        <Link to={`/companies/${encodeURIComponent(row.company)}/projection`} className={linkStyle}>
          {row.company}
        </Link>
        <span className="block text-size-caption font-body text-muted">{row.name}</span>
      </th>
      <td className={`${CELL} min-w-row-label whitespace-normal`}>
        <ProjectionState state={row.state} settledAt={row.settled_at} />
      </td>
      {CASES.map((each) => {
        const yearly = found(each.value)?.yearly_return_pct ?? null
        return (
          <td key={each.value} className={CELL}>
            {yearly === null ? '—' : signedPercent(yearly)}
          </td>
        )
      })}
      {STATUSES.map((each) => (
        <td key={each.value} className={CELL}>
          {counts?.[each.value] ?? '—'}
        </td>
      ))}
    </tr>
  )
}
