import type { CompanyEntry } from '../../api/companies.ts'
import type { ProjectionList } from '../../api/projections.ts'
import { JobStatus } from '../../features/jobs/JobStatus.tsx'
import { Button, ButtonLink } from '../../ui/Button.tsx'
import { calendarDay, changeTone, counted, shortFigure, signedPercent } from '../../ui/format.ts'
import { WhenColumns, WhenStacked } from '../../ui/RowTable.tsx'
import { Change } from '../../ui/Stat.tsx'
import { Status } from '../../ui/Status.tsx'
import { Text } from '../../ui/Text.tsx'
import { VisuallyHidden } from '../../ui/VisuallyHidden.tsx'
import { DEPTH_WORDS } from './depth.ts'

type Revenue = NonNullable<CompanyEntry['revenue']>
type Listed = ProjectionList['projections'][number]

export function Identity({ ticker, name }: { ticker: string; name: string }) {
  return (
    <>
      <Text kind="strong" className="block">
        {ticker}
      </Text>
      <Text kind="note" className="block">
        {name}
      </Text>
    </>
  )
}

export function RevenueFigure({ revenue }: { revenue: Revenue }) {
  const latest = revenue.years.at(-1)
  const known = revenue.last_known

  if (latest?.value == null && !known) return <NoRevenue />

  return (
    <>
      <Text kind="strong" className="block">
        {shortFigure(latest?.value ?? known!.value!, 'USD')}
      </Text>
      {known ? (
        <Text kind="quiet" className="block">
          <VisuallyHidden>No FY{latest?.fiscal_year} figure. </VisuallyHidden>
          Last known FY{known.fiscal_year}
        </Text>
      ) : (
        latest && (
          <Text kind="quiet" className="block">
            <WhenColumns>FY{latest.fiscal_year}</WhenColumns>
          </Text>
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
      <Change tone={changeTone(growth)}>{text}</Change> <VisuallyHidden>from FY{before}</VisuallyHidden>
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
        {updated && (
          <Text kind="quiet" className="block">
            {calendarDay(updated)}
          </Text>
        )}
      </WhenColumns>
      <WhenStacked>
        <Text kind="quiet">
          {DEPTH_WORDS[depth]}
          {year && ` · FY${year}`}
        </Text>
      </WhenStacked>
    </>
  )
}

export const notesAction = ({ warning, attention, loaded_at }: CompanyEntry) =>
  Boolean(warning) || (loaded_at !== null && attention.length > 0)

export function CompanyState({ company, onNotes }: { company: CompanyEntry; onNotes: () => void }) {
  const { jobs, loaded_at, warning, attention, ticker } = company
  const action = notesAction(company) && (
    <Status
      status={warning ? 'warning' : 'notes'}
      onOpen={onNotes}
      label={<Named word={warning ? 'Warning' : counted(attention.length, 'note', 'notes')} ticker={ticker} />}
    />
  )
  if (jobs.length > 0)
    return (
      <span className="inline-flex flex-wrap items-center justify-end gap-x-3 gap-y-1 @2xl:justify-start">
        <JobStatus jobs={jobs} firstLoad={!loaded_at} />
        {action}
      </span>
    )
  if (action) return action
  return loaded_at ? <Status status="fine" label="Up to date" /> : <Status status="failed" label="Not loaded" />
}

function Named({ word, ticker }: { word: string; ticker: string }) {
  return (
    <>
      {word} <VisuallyHidden>for {ticker}</VisuallyHidden>
    </>
  )
}

export const baseCase = (projection: Listed) => projection.cases.find((each) => each.case === 'base')

export function yearlyReturn(projection: Listed) {
  const yearly = baseCase(projection)?.yearly_return_pct
  if (yearly === undefined) return 'Not valued'
  return yearly === null ? '—' : `${signedPercent(yearly)} a year`
}

type BaseProps = {
  projection: Listed
  /** Offered where nothing else in the row opens its notes. */
  onTracking?: () => void
  /** Says which case it is, where no column head does. */
  named?: boolean
}

export function BaseReturn({ projection, onTracking, named }: BaseProps) {
  const { company } = projection
  const words = yearlyReturn(projection)

  return (
    <span
      className={named ? 'flex flex-wrap items-center justify-between gap-x-3' : 'flex flex-wrap items-center gap-x-3'}
    >
      <ButtonLink variant="plain" className="-ml-3" to={`/companies/${company}/projection`}>
        <span className="whitespace-nowrap">
          {named && (words === 'Not valued' ? 'Base · ' : 'Base ')}
          {words}
        </span>{' '}
        <VisuallyHidden>{named ? `for ${company}` : `base case of ${company}`}</VisuallyHidden>
      </ButtonLink>
      {onTracking && (
        <Button variant="plain" className={named ? '-mr-3' : '-ml-3'} aria-haspopup="dialog" onClick={onTracking}>
          Tracking <VisuallyHidden>for {company}</VisuallyHidden>
        </Button>
      )}
    </span>
  )
}
