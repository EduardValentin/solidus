import { ChevronRight, Star } from 'lucide-react'
import { useState } from 'react'

import { useSetFavourite, type CompanyEntry } from '../../api/companies.ts'
import type { ProjectionList } from '../../api/projections.ts'
import { Button, IconButton } from '../../ui/Button.tsx'
import { RowTable, WhenColumns, WhenStacked, type Columns, type Row } from '../../ui/RowTable.tsx'
import { MiniBars } from '../../ui/MiniBars.tsx'
import { Notice } from '../../ui/Notice.tsx'
import { State } from '../../ui/State.tsx'
import { Text } from '../../ui/Text.tsx'
import { VisuallyHidden } from '../../ui/VisuallyHidden.tsx'
import {
  BaseReturn,
  CompanyState,
  Depth,
  Growth,
  Identity,
  NoRevenue,
  RevenueFigure,
  notesAction,
} from './cells.tsx'
import { CompanyNotes } from './CompanyNotes.tsx'
import { NO_FILTER, matches } from './filter.ts'
import { Filters } from './Filters.tsx'
import { LoadProgress } from '../../features/companies/LoadProgress.tsx'
import { useKeptFilter } from './useKeptFilter.ts'
import type { Loads } from '../../features/companies/useLoads.ts'

type Key = 'favourite' | 'company' | 'trend' | 'revenue' | 'growth' | 'depth' | 'status' | 'base' | 'open'

const companyColumns = (withBase: boolean): Columns<Key> => [
  { key: 'favourite', head: 'Favourite', unseenHead: true, stacked: 'lead' },
  { key: 'company', head: 'Company', share: 1.7, stacked: 'title' },
  { key: 'trend', head: 'Revenue · 5Y', share: 0.8, stacked: 'middle', align: 'end' },
  { key: 'revenue', head: 'Revenue', share: 0.8, stacked: 'end', align: 'end' },
  { key: 'growth', head: 'YoY', share: 0.6, stacked: 'none', align: 'end' },
  { key: 'depth', head: 'Depth', share: 0.9, stacked: 'below' },
  { key: 'status', head: 'Status', share: 0.9, stacked: 'belowEnd' },
  ...(withBase ? [{ key: 'base', head: 'Base case', share: 0.9, stacked: 'none', secondary: true } as const] : []),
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
  const columns = companyColumns(shown.some((company) => projected.has(company.ticker)))

  function row(company: CompanyEntry): Row<Key> {
    const { ticker, name, revenue, loaded_at, jobs } = company
    const failed = favourite.isError && favourite.variables.ticker === ticker ? favourite.error : null
    const projection = projected.get(ticker)
    const state = <CompanyState company={company} onNotes={() => setNotes(ticker)} />
    const arriving = !revenue && !loaded_at
    const tracking = projection && !notesAction(company) ? () => setNotes(ticker) : undefined
    const noted = failed || jobs.some((job) => job.progress) || (!loaded_at && jobs.length === 0)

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
        base: projection && <BaseReturn projection={projection} onTracking={tracking} />,
        open: <ChevronRight aria-hidden size={18} className="text-quiet" />,
      },
      note: (noted || projection) && (
        // Where the base case has no column of its own, it takes a line under the company.
        <div className={noted ? undefined : '@4xl:hidden'}>
          {noted && <Note company={company} loads={loads} error={failed} />}
          {projection && (
            <div className="@4xl:hidden">
              <BaseReturn projection={projection} onTracking={tracking} named />
            </div>
          )}
        </div>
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
      {running && (
        <Text kind="note" as="p">
          {running}
        </Text>
      )}
      {!loaded_at &&
        jobs.length === 0 &&
        (load ? (
          <LoadProgress load={load} onRetry={retry} />
        ) : (
          <Notice
            tone="loss"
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
      {error && <Notice tone="loss">{error.message}</Notice>}
    </div>
  )
}
