import { ArrowLeft } from 'lucide-react'

import { useUsage } from '../../api/usage.ts'
import { Button, ButtonLink } from '../../ui/Button.tsx'
import { sentence } from '../../ui/format.ts'
import { Page } from '../../ui/Page.tsx'
import { Skeleton, State } from '../../ui/State.tsx'
import { CompanyFilter, useChosenCompany } from './CompanyFilter.tsx'
import { RunsTable } from './RunsTable.tsx'
import { TotalsTables } from './TotalsTables.tsx'

export function UsagePage() {
  const [company] = useChosenCompany()
  const { data, error, refetch } = useUsage(company)

  return (
    <Page
      title="Usage"
      actions={<CompanyFilter />}
      back={
        <ButtonLink to="/runs" variant="plain" icon={ArrowLeft}>
          Runs
        </ButtonLink>
      }
    >
      {data ? (
        data.totals.all.runs === 0 ? (
          <State kind="empty">{company ? `No run yet for ${company}.` : 'No run yet.'}</State>
        ) : (
          <>
            <p className="text-caption text-quiet">{sentence(data.estimate_note)}</p>
            <TotalsTables report={data} />
            <RunsTable key={company} company={company} />
          </>
        )
      ) : error ? (
        <State kind="failure" action={<Button onClick={() => void refetch()}>Try again</Button>}>
          The usage could not be read: {error.message}
        </State>
      ) : (
        <Skeleton label="Loading usage" lines={6} />
      )}
    </Page>
  )
}
