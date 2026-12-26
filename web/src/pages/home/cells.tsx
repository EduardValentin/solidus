import type { CompanyEntry } from '../../api/companies.ts'
import type { ProjectionList } from '../../api/projections.ts'
import { ButtonLink } from '../../ui/Button.tsx'
import { calendarDay, counted, shortFigure, signedPercent } from '../../ui/format.ts'
import { WhenColumns, WhenStacked } from '../../ui/RowTable.tsx'
import { Change } from '../../ui/Stat.tsx'
import { Status } from '../../ui/Status.tsx'
import { VisuallyHidden } from '../../ui/VisuallyHidden.tsx'
import { DEPTH_WORDS } from './depth.ts'

type Revenue = NonNullable<CompanyEntry['revenue']>
type Listed = ProjectionList['projections'][number]

export function Identity({ ticker, name }: { ticker: string; name: string }) {
  return (
    <>
      <span className="block text-body font-medium">{ticker}</span>
      <span className="block text-caption text-secondary">{name}</span>
    </>
  )
}

export function RevenueFigure({ revenue }: { revenue: Revenue }) {
  const latest = revenue.years.at(-1)
  const known = revenue.last_known

  if (latest?.value == null && !known) return <NoRevenue />

  return (
    <>
      <span className="block text-body font-medium">{shortFigure(latest?.value ?? known!.value!, 'USD')}</span>
      {known ? (
        <span className="block text-caption text-quiet">
          <VisuallyHidden>No FY{latest?.fiscal_year} figure. </VisuallyHidden>
          Last known FY{known.fiscal_year}
        </span>
      ) : (
        latest && (
          <span className="block text-caption text-quiet">
            <WhenColumns>FY{latest.fiscal_year}</WhenColumns>
          </span>
        )
      )}
      <span className="block text-caption">
        <WhenStacked>
          <Growth revenue={revenue} />
        </WhenStacked>
      </span>
    </>
  )
}

export function NoRevenue() {
  return (
    <>
      <span aria-hidden className="text-quiet">
        —
      </span>
      <VisuallyHidden>No revenue</VisuallyHidden>
    </>
  )
}

export function Growth({ revenue }: { revenue: Revenue }) {
  const { growth_pct: growth, compared_with: before } = revenue
  if (growth === null) return null
  const text = signedPercent(growth)
  return (
    <>
      <Change tone={text.startsWith('+') ? 'gain' : text.startsWith('−') ? 'loss' : 'neutral'}>{text}</Change>
      {' '}
      <VisuallyHidden>from FY{before}</VisuallyHidden>
    </>
  )
}

export function Depth({ company }: { company: CompanyEntry }) {
  const { depth, refreshed_at, loaded_at, revenue } = company
  if (!depth) return null
  const updated = refreshed_at ?? loaded_at
  const year = revenue?.years.at(-1)?.fiscal_year

  return (
    <>
      <WhenColumns>
        <span className="block">{DEPTH_WORDS[depth]}</span>
        {updated && <span className="block text-caption text-quiet">{calendarDay(updated)}</span>}
      </WhenColumns>
      <WhenStacked>
        <span className="text-caption text-quiet">
          {DEPTH_WORDS[depth]}
          {year && ` · FY${year}`}
        </span>
      </WhenStacked>
    </>
  )
}

export function CompanyState({ company, onNotes }: { company: CompanyEntry; onNotes: () => void }) {
  const { jobs, loaded_at, warning, attention, ticker } = company
  const working = jobs.some((job) => job.status === 'running')

  if (jobs.length > 0) return <Status status={working ? (loaded_at ? 'running' : 'loading') : 'waiting'} />
  if (!loaded_at) return <Status status="failed" label="Not loaded" />
  if (warning) return <Status status="warning" onOpen={onNotes} label={<Named word="Warning" ticker={ticker} />} />
  if (attention.length > 0)
    return (
      <Status
        status="notes"
        onOpen={onNotes}
        label={<Named word={counted(attention.length, 'note', 'notes')} ticker={ticker} />}
      />
    )
  return <Status status="fine" label="Up to date" />
}

function Named({ word, ticker }: { word: string; ticker: string }) {
  return (
    <>
      {word} <VisuallyHidden>for {ticker}</VisuallyHidden>
    </>
  )
}

export function BaseReturn({ projection }: { projection: Listed }) {
  const yearly = projection.cases.find((each) => each.case === 'base')?.yearly_return_pct
  if (yearly === undefined) return <span className="text-caption text-quiet">Not valued</span>
  return (
    <ButtonLink variant="plain" to={`/companies/${projection.company}/projection`}>
      {yearly === null ? '—' : `${signedPercent(yearly)} a year`}
      {' '}
      <VisuallyHidden>base case of {projection.company}</VisuallyHidden>
    </ButtonLink>
  )
}
