import { PageHeading } from '../../app/PageHeading.tsx'
import { useUsage } from '../../api/usage.ts'
import { Button } from '../../ui/Button.tsx'
import { Notice } from '../../ui/Notice.tsx'
import { Spinner } from '../../ui/Spinner.tsx'
import { CompanyFilter, useChosenCompany } from './CompanyFilter.tsx'
import { RunsTable } from './RunsTable.tsx'
import { TotalsTables } from './TotalsTables.tsx'

export function UsagePage() {
  const [company] = useChosenCompany()

  return (
    <div className="mx-auto max-w-reading">
      <PageHeading title="Usage" />
      <Usage company={company} />
    </div>
  )
}

function Usage({ company }: { company: string | null }) {
  const { data, error, refetch } = useUsage(company, 0)

  return (
    <>
      {data && <p className="my-14 text-size-note text-muted">{data.estimate_note}</p>}
      <div className="mb-20">
        <CompanyFilter />
      </div>
      {data ? (
        data.totals.all.runs === 0 ? (
          <Notice>{company ? `No run yet for ${company}.` : 'No run yet.'}</Notice>
        ) : (
          <>
            <TotalsTables report={data} />
            <RunsTable key={company} company={company} note={data.estimate_note} />
          </>
        )
      ) : error ? (
        <Notice role="alert" tone="concern">
          <p className="mb-8">The usage could not be read: {error.message}</p>
          <Button onClick={() => refetch()}>Try again</Button>
        </Notice>
      ) : (
        <Notice>
          <Spinner label="Loading usage" />
        </Notice>
      )}
    </>
  )
}
