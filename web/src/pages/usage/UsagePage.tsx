import { ArrowLeft } from 'lucide-react'

import { useUsage } from '../../api/usage.ts'
import { ButtonLink } from '../../ui/Button.tsx'
import { sentence } from '../../ui/format.ts'
import { Page } from '../../ui/Page.tsx'
import { ReadFailure } from '../../ui/ReadState.tsx'
import { Skeleton, State } from '../../ui/State.tsx'
import { Text } from '../../ui/Text.tsx'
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
      {error && <ReadFailure what="The usage" error={error} onRetry={refetch} retained={data !== undefined} />}
      {!data ? (
        !error && <Skeleton label="Loading usage" lines={6} />
      ) : data.totals.all.runs === 0 ? (
        <State kind="empty">{company ? `No run yet for ${company}.` : 'No run yet.'}</State>
      ) : (
        <>
          <Text kind="quiet" as="p">
            {sentence(data.estimate_note)}
          </Text>
          <TotalsTables report={data} />
          <RunsTable key={company} company={company} />
        </>
      )}
    </Page>
  )
}
