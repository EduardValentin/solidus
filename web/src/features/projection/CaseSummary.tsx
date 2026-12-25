import type { CaseName, Projection, ProjectionCase } from '../../api/projections.ts'
import { boxStyle } from '../../ui/boxStyle.ts'
import { formatFigure, signedPercent } from '../../ui/format.ts'

const CASES: { name: CaseName; label: string }[] = [
  { name: 'bull', label: 'Bull' },
  { name: 'base', label: 'Base' },
  { name: 'bear', label: 'Bear' },
]

const RETURN =
  'm-0 mt-4 text-size-feature leading-title font-heading tracking-[-0.035em] max-tablet:text-size-small-figure max-[370px]:text-size-brand'

/** The three cases side by side: the yearly return of each and where it stands in the last year. */
export function CaseSummary({ projection }: { projection: Projection }) {
  const last = projection.fiscal_years.at(-1)!

  return (
    <section className={boxStyle}>
      <h2 className="mt-0">Annual return</h2>
      <p className="text-size-note text-muted">Share price and figures of FY{last}; revenue in US dollars, millions.</p>
      <dl className="m-0 mt-12 grid grid-cols-3 gap-12 max-tablet:gap-6">
        {CASES.map(({ name, label }) => (
          <Column key={name} label={label} found={projection.cases.find((each) => each.case === name)} last={last} />
        ))}
      </dl>
      {projection.warnings.length > 0 && (
        <ul className="m-0 mt-14 pl-20 text-size-note text-watch">
          {projection.warnings.map((warning) => (
            <li key={warning} className="list-disc">
              {warning}
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}

function Column({ label, found, last }: { label: string; found: ProjectionCase | undefined; last: number }) {
  const figures = found?.years.find((year) => year.fiscal_year === last)?.figures
  const yearly = found?.yearly_return_pct ?? null
  const beneath = [
    ['Share price', formatFigure(found?.share_price ?? null, 'USD per share')],
    ['Revenue', formatFigure(figures?.revenue ?? null, 'USD')],
    ['EPS', formatFigure(figures?.eps ?? null, 'USD per share')],
  ]

  return (
    <div className="min-w-0">
      <dt className="text-size-note text-muted">{label}</dt>
      <dd className={`${RETURN} ${tone(label, yearly)}`}>
        {yearly === null ? (
          '—'
        ) : (
          <>
            {signedPercent(yearly).slice(0, -1)}
            <span className="text-[length:0.64em]">%</span>
          </>
        )}
      </dd>
      {beneath.map(([name, value]) => (
        <dd key={name} className="m-0 mt-8 text-size-note">
          <span className="block text-size-caption text-muted">{name}</span>
          {value}
        </dd>
      ))}
    </div>
  )
}

// A loss reads as one in any case; of the gains, only the bull case is coloured, as in the mockup.
function tone(label: string, yearly: number | null) {
  if (yearly === null) return ''
  if (yearly < 0) return 'text-concern'
  return label === 'Bull' && yearly > 0 ? 'text-fine' : ''
}
