import type { CompanyEntry } from '../../api/companies.ts'
import type { ProjectionList } from '../../api/projections.ts'
import { ButtonLink } from '../../ui/Button.tsx'
import { Dialog } from '../../ui/Dialog.tsx'
import { Facts } from '../../ui/Facts.tsx'
import { day, shortFigure } from '../../ui/format.ts'
import { Notice } from '../../ui/Notice.tsx'
import { baseCase, yearlyReturn } from './cells.tsx'

type Listed = ProjectionList['projections'][number]

type Props = { company?: CompanyEntry; projection?: Listed; onClose: () => void }

/** Everything the list row is too small to say about one company. */
export function CompanyNotes({ company, projection, onClose }: Props) {
  return (
    <Dialog
      open={company !== undefined}
      title={company ? `${company.ticker} notes` : ''}
      onClose={onClose}
      footer={
        company && (
          <ButtonLink variant="primary" to={`/companies/${company.ticker}`}>
            Open {company.ticker}
          </ButtonLink>
        )
      }
    >
      {company && <Notes company={company} projection={projection} />}
    </Dialog>
  )
}

function Notes({ company, projection }: { company: CompanyEntry; projection?: Listed }) {
  const { attention, warning, revenue, refreshed_at, loaded_at } = company
  const updated = refreshed_at ?? loaded_at
  const latest = revenue?.years.at(-1)
  const counts = projection && baseCase(projection)?.counts

  return (
    <div className="grid gap-4">
      {warning && <Notice tone="warn">{warning}</Notice>}
      {attention.length > 0 && (
        <ul aria-label="Needs attention" className="grid gap-2 text-control">
          {attention.map((sentence) => (
            <li key={sentence}>{sentence}</li>
          ))}
        </ul>
      )}
      <Facts
        facts={[
          ...(updated ? [['Refreshed', day(updated)] as [string, string]] : []),
          ...(latest?.value != null
            ? [[`Revenue FY${latest.fiscal_year}`, shortFigure(latest.value, 'USD')] as [string, string]]
            : []),
          ...(projection ? [['Base case', yearlyReturn(projection)] as [string, string]] : []),
          ...(counts
            ? [
                [
                  'Base case tracking',
                  `${counts.ahead} ahead, ${counts.on_track} on track, ${counts.behind} behind, ${counts.no_data} no data`,
                ] as [string, string],
              ]
            : []),
        ]}
      />
    </div>
  )
}
