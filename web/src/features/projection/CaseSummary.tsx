import type { CaseName, Projection, ProjectionCase } from '../../api/projections.ts'
import { Button } from '../../ui/Button.tsx'
import { Comparison } from '../../ui/Comparison.tsx'
import { formatFigure, signedPercent } from '../../ui/format.ts'
import { Notice } from '../../ui/Notice.tsx'
import { Panel } from '../../ui/Panel.tsx'
import { CASES } from './cases.ts'

/** The three cases side by side: the yearly return of each and where it stands in the last year. */
export function CaseSummary({ projection, shown, onChange }: {
  projection: Projection
  shown?: CaseName
  onChange?: (name: CaseName) => void
}) {
  const last = projection.fiscal_years.at(-1)!
  const cases = CASES.map(({ value, label }) => ({
    value,
    label,
    found: projection.cases.find((each) => each.case === value),
  }))
  const inLastYear = (found: ProjectionCase | undefined, name: string) =>
    found?.years.find((year) => year.fiscal_year === last)?.figures[name] ?? null

  return (
    <Panel title="Case comparison" meta={`To FY${last}`}>
      <div className="grid min-w-0 gap-3">
        <Comparison
          caption="The three cases"
          columns={cases.map(({ value, label, found }) => ({
            key: value,
            selected: shown === undefined ? undefined : shown === value,
            label: onChange ? (
              <Button variant="plain" aria-pressed={shown === value} onClick={() => onChange(value)}>
                {label}
              </Button>
            ) : label,
            tone: tone(value, found?.yearly_return_pct ?? null),
          }))}
          rows={[
            {
              label: 'Annual return',
              values: cases.map(({ found }) =>
                found?.yearly_return_pct == null ? '—' : signedPercent(found.yearly_return_pct),
              ),
            },
            {
              label: 'Share price',
              values: cases.map(({ found }) => formatFigure(found?.share_price ?? null, 'USD per share')),
            },
            {
              label: 'Revenue, $M',
              values: cases.map(({ found }) => formatFigure(inLastYear(found, 'revenue'), 'USD')),
            },
            {
              label: 'EPS',
              values: cases.map(({ found }) => formatFigure(inLastYear(found, 'eps'), 'USD per share')),
            },
          ]}
        />
        {projection.warnings.length > 0 && (
          <Notice tone="warn">
            <ul>
              {projection.warnings.map((warning) => (
                <li key={warning}>{warning}</li>
              ))}
            </ul>
          </Notice>
        )}
      </div>
    </Panel>
  )
}

// A loss reads as one in any case; of the gains, only the bull case is coloured.
function tone(shown: CaseName, yearly: number | null) {
  if (yearly === null) return undefined
  if (yearly < 0) return 'loss'
  return shown === 'bull' && yearly > 0 ? 'gain' : undefined
}
