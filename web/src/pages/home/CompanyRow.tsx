// The roles of CompanyTable's cells are spelled out; see there.
/* eslint-disable jsx-a11y-x/no-interactive-element-to-noninteractive-role */
import { Link } from 'react-router'

import { useSetFavourite, type CompanyEntry } from '../../api/companies.ts'
import { Badge } from '../../ui/Badge.tsx'
import { Button } from '../../ui/Button.tsx'
import { linkStyle } from '../../ui/linkStyle.ts'
import { age, growthWords, shortFigure } from '../../ui/format.ts'
import { MiniBars } from '../../ui/MiniBars.tsx'
import { Notice } from '../../ui/Notice.tsx'
import { VisuallyHidden } from '../../ui/VisuallyHidden.tsx'
import { DEPTH_WORDS } from './depth.ts'
import { JobBadge } from '../../ui/JobBadge.tsx'

export function CompanyRow({ company }: { company: CompanyEntry }) {
  const favourite = useSetFavourite()
  const { ticker, name, revenue } = company

  return (
    <tr
      role="row"
      className="flex flex-wrap items-center gap-10 border-t border-border py-10"
    >
      <td role="cell">
        <Button
          variant="plain"
          aria-label={`Favourite ${ticker}`}
          aria-pressed={company.favourite}
          className={`text-[length:var(--space-24)] ${company.favourite ? 'text-watch' : 'text-star'}`}
          onClick={() => favourite.mutate({ ticker, favourite: !company.favourite })}
        >
          <span aria-hidden="true">{company.favourite ? '★' : '☆'}</span>
        </Button>
      </td>
      <th
        role="rowheader"
        scope="row"
        className="w-[calc(var(--size-company)-var(--size-target)-var(--space-10))] text-left max-tablet:w-[calc(100%-var(--size-target)-var(--space-10))]"
      >
        <Link to={`/companies/${ticker}`} className="block rounded-control hover:bg-hover hover:text-focus">
          <span className="block text-size-heading font-label">{ticker}</span>
          <span className="block text-size-note font-body text-muted">{name}</span>
        </Link>
      </th>
      <td role="cell" className="mx-auto flex items-center gap-10 max-tablet:mx-0">
        {revenue ? <Revenue revenue={revenue} /> : <NoRevenue />}
      </td>
      <td role="cell" className="w-state max-tablet:w-full">
        <Status company={company} />
        {company.loaded_at && (
          <Link
            to={`/companies/${encodeURIComponent(ticker)}/questions`}
            aria-label={`Questions about ${ticker}`}
            className={linkStyle}
          >
            Questions
          </Link>
        )}
        {favourite.isError && (
          <Notice role="alert" tone="concern" className="my-4">
            {favourite.error.message}
          </Notice>
        )}
      </td>
    </tr>
  )
}

function Revenue({ revenue }: { revenue: NonNullable<CompanyEntry['revenue']> }) {
  const latest = revenue.years.at(-1)
  const known = revenue.last_known
  const change =
    revenue.growth_pct === null ? null : `${growthWords(revenue.growth_pct)} vs FY${revenue.compared_with}`

  return (
    <>
      <MiniBars values={revenue.years.map((year) => year.value)} />
      <span className="min-w-quote">
        {latest?.value != null && <b className="block text-size-heading">{shortFigure(latest.value, 'USD')}</b>}
        <span className="block text-size-note text-muted">
          {/* The column heading already says it to a screen reader. */}
          <span aria-hidden="true">Revenue </span>
          {latest && !known && `FY${latest.fiscal_year}`}
        </span>
        {latest && known && (
          <span className="block text-size-note text-muted">
            No FY{latest.fiscal_year} figure. Last known: {shortFigure(known.value!, 'USD')} in FY{known.fiscal_year}.
          </span>
        )}
        {change && (
          <span
            className={`block text-size-note ${change.startsWith('Up') ? 'text-fine' : change.startsWith('Down') ? 'text-concern' : 'text-muted'}`}
          >
            {change}
          </span>
        )}
      </span>
    </>
  )
}

function NoRevenue() {
  return (
    <>
      <span aria-hidden="true" className="w-mini max-tablet:hidden" />
      <span className="min-w-quote">
        — <VisuallyHidden>No revenue</VisuallyHidden>
      </span>
    </>
  )
}

function Status({ company }: { company: CompanyEntry }) {
  const { attention, warning, jobs, depth, loaded_at, refreshed_at } = company
  const updated = refreshed_at ?? loaded_at

  return (
    <>
      {attention.length > 0 ? (
        <Badge tone="watch" symbol={<WatchSymbol />}>
          Needs attention
        </Badge>
      ) : (
        loaded_at &&
        jobs.length === 0 && (
          <Badge tone="fine" symbol="✓">
            Up to date
          </Badge>
        )
      )}
      {attention.map((sentence) => (
        <p key={sentence} className="mt-4 text-size-note text-muted">
          {sentence}
        </p>
      ))}
      {warning && <p className="mt-4 text-size-note text-watch">{warning}</p>}
      {jobs.map((job) => (
        <p key={job.id} className="mt-4 flex flex-wrap items-center gap-6 text-size-note text-muted">
          <JobBadge job={job} />
          {job.progress}
        </p>
      ))}
      {depth && (
        <p className="mt-4 text-size-note text-muted">
          {DEPTH_WORDS[depth]}
          {updated && ` · ${age(updated)}`}
        </p>
      )}
    </>
  )
}

function WatchSymbol() {
  return (
    <svg
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.9"
      strokeLinecap="round"
      strokeLinejoin="round"
      className="size-icon flex-none"
    >
      <path d="M12 3 22 21H2ZM12 10v4M12 17v.3" />
    </svg>
  )
}
