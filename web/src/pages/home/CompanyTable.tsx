import { ChevronRight, Star } from 'lucide-react'
import { useState } from 'react'

import { useSetFavourite, type CompanyEntry } from '../../api/companies.ts'
import type { ProjectionList } from '../../api/projections.ts'
import { Button, IconButton } from '../../ui/Button.tsx'
import { RowTable, WhenColumns, WhenStacked, type Column, type Row } from '../../ui/RowTable.tsx'
import { MiniBars } from '../../ui/MiniBars.tsx'
import { Notice } from '../../ui/Notice.tsx'
import { State } from '../../ui/State.tsx'
import { VisuallyHidden } from '../../ui/VisuallyHidden.tsx'
import { BaseReturn, CompanyState, Depth, Growth, Identity, NoRevenue, RevenueFigure } from './cells.tsx'
import { CompanyNotes } from './CompanyNotes.tsx'
import { NO_FILTER, matches } from './filter.ts'
import { Filters } from './Filters.tsx'
import { LoadProgress } from './LoadProgress.tsx'
import { useKeptFilter } from './useKeptFilter.ts'
import type { Loads } from './useLoads.ts'

type Key = 'favourite' | 'company' | 'trend' | 'revenue' | 'growth' | 'depth' | 'status' | 'base' | 'open'

const COLUMNS: Column<Key>[] = [
  { key: 'favourite', head: 'Favourite', unseenHead: true, stacked: 'lead', controls: true },
  { key: 'company', head: 'Company', share: 1.7, stacked: 'title' },
  { key: 'trend', head: 'Revenue · 5Y', share: 0.8, stacked: 'middle', align: 'end' },
  { key: 'revenue', head: 'Revenue', share: 0.8, stacked: 'end', align: 'end' },
  { key: 'growth', head: 'YoY', share: 0.6, stacked: 'none', align: 'end' },
  { key: 'depth', head: 'Depth', share: 0.9, stacked: 'below' },
  { key: 'status', head: 'Status', share: 0.9, stacked: 'belowEnd', controls: true },
  { key: 'base', head: 'Base case', share: 0.9, stacked: 'none', secondary: true, controls: true },
  { key: 'open', head: 'Open', unseenHead: true, stacked: 'none' },
]

type Props = {
  companies: CompanyEntry[]
  projections?: ProjectionList['projections']
  loads: Loads
  onFollow?: (href: string) => void
}

export function CompanyTable({ companies, projections = [], loads, onFollow }: Props) {
  const [filter, setFilter] = useKeptFilter()
  const [notes, setNotes] = useState<string>()
  const favourite = useSetFavourite()
  const projected = new Map(projections.map((each) => [each.company, each]))
  const shown = companies.filter((company) => matches(company, filter))
  const columns = shown.some((company) => projected.has(company.ticker))
    ? COLUMNS
    : COLUMNS.filter((column) => column.key !== 'base')

  function row(company: CompanyEntry): Row<Key> {
    const { ticker, name, revenue, loaded_at, jobs } = company
    const failed = favourite.isError && favourite.variables.ticker === ticker ? favourite.error : null
    const projection = projected.get(ticker)
    const state = <CompanyState company={company} onNotes={() => setNotes(ticker)} />
    const arriving = !revenue && !loaded_at

    return {
      key: ticker,
      to: `/companies/${ticker}`,
      cells: {
        favourite: (
          <IconButton
            icon={Star}
            label={`Favourite ${ticker}`}
            pressed={company.favourite}
            onClick={() => favourite.mutate({ ticker, favourite: !company.favourite })}
          />
        ),
        company: <Identity ticker={ticker} name={name} />,
        trend: revenue && <MiniBars values={revenue.years.map((year) => year.value)} className="w-16 @2xl:w-21" />,
        revenue: revenue ? (
          <RevenueFigure revenue={revenue} />
        ) : arriving ? (
          <WhenStacked>{state}</WhenStacked>
        ) : (
          <NoRevenue />
        ),
        growth: revenue && <Growth revenue={revenue} />,
        depth: <Depth company={company} />,
        status: arriving ? <WhenColumns>{state}</WhenColumns> : state,
        base: projection && <BaseReturn projection={projection} />,
        open: <ChevronRight aria-hidden size={18} className="text-quiet" />,
      },
      note: (failed || jobs.some((job) => job.progress) || (!loaded_at && jobs.length === 0)) && (
        <Note company={company} loads={loads} error={failed} />
      ),
    }
  }

  return (
    <>
      <Filters filter={filter} onChange={setFilter} />
      <VisuallyHidden>
        <span role="status">{shown.length === 1 ? '1 company' : `${shown.length} companies`}</span>
      </VisuallyHidden>
      {shown.length === 0 ? (
        <State kind="unmatched" action={<Button onClick={() => setFilter(NO_FILTER)}>Clear filters</Button>}>
          No company matches these filters.
        </State>
      ) : (
        <RowTable
          label="Favourites first"
          columns={columns}
          rows={shown.map(row)}
          onFollow={(ticker) => onFollow?.(`/companies/${ticker}`)}
        />
      )}
      <CompanyNotes
        company={companies.find((company) => company.ticker === notes)}
        projection={notes ? projected.get(notes) : undefined}
        onClose={() => setNotes(undefined)}
      />
    </>
  )
}

type NoteProps = { company: CompanyEntry; loads: Loads; error: Error | null }

function Note({ company, loads, error }: NoteProps) {
  const { ticker, name, loaded_at, jobs, attention } = company
  const load = loads.loads[ticker]
  const running = jobs[0]?.progress
  const retry = () => loads.load({ ticker, name, loaded: false })

  return (
    <div className="grid gap-2 pt-1">
      {running && <p className="text-caption text-secondary">{running}</p>}
      {!loaded_at &&
        jobs.length === 0 &&
        (load ? (
          <LoadProgress load={load} onRetry={retry} />
        ) : (
          <Notice
            tone="concern"
            role="status"
            action={
              <Button onClick={retry}>
                Retry <VisuallyHidden>loading {name}</VisuallyHidden>
              </Button>
            }
          >
            {attention.join('. ')}
          </Notice>
        ))}
      {error && <Notice tone="concern">{error.message}</Notice>}
    </div>
  )
}
