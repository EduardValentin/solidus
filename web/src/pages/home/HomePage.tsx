import { Plus } from 'lucide-react'
import { useState } from 'react'

import { useCompanies } from '../../api/companies.ts'
import { useProjections } from '../../api/projections.ts'
import { Button } from '../../ui/Button.tsx'
import { ListRow, RecordList } from '../../ui/ListRow.tsx'
import { Notice } from '../../ui/Notice.tsx'
import { Page } from '../../ui/Page.tsx'
import { Skeleton, State } from '../../ui/State.tsx'
import { useReturnFocus } from '../../ui/useReturnFocus.ts'
import { AddCompany } from './AddCompany.tsx'
import { CompanyTable } from './CompanyTable.tsx'
import { LoadProgress } from './LoadProgress.tsx'
import { useLoads } from './useLoads.ts'

// The most the service gives in one answer.
const EVERY_PROJECTION = 200

export function HomePage() {
  const { data, error, refetch } = useCompanies()
  // Only adds a column, so the list neither waits for it nor fails with it.
  const projections = useProjections({ limit: EVERY_PROJECTION }).data?.pages[0].projections
  const [adding, setAdding] = useState(false)
  const loads = useLoads()
  const leaving = useReturnFocus('companies', data !== undefined)
  // Asked for here and not yet listed by the service: followed on the page once the dialog is closed.
  const unlisted = Object.values(loads.loads).filter(
    (load) => !data?.some((company) => company.ticker === load.match.ticker),
  )

  return (
    <Page
      title="Companies"
      actions={
        <Button variant="primary" icon={Plus} aria-haspopup="dialog" onClick={() => setAdding(true)}>
          Add company
        </Button>
      }
    >
      {error && (
        <Notice tone="concern" action={<Button onClick={() => refetch()}>Try again</Button>}>
          The companies could not be read: {error.message}
        </Notice>
      )}
      {!adding && unlisted.length > 0 && (
        <RecordList frame="plain" aria-label="Being added">
          {unlisted.map(({ match, ...rest }) => (
            <ListRow
              key={match.ticker}
              title={match.ticker}
              detail={match.name}
              note={<LoadProgress load={{ match, ...rest }} onRetry={() => loads.load(match)} />}
            />
          ))}
        </RecordList>
      )}
      {data?.length === 0 ? (
        unlisted.length === 0 && <State kind="empty">No company yet</State>
      ) : data ? (
        <CompanyTable companies={data} projections={projections} loads={loads} onFollow={leaving} />
      ) : (
        !error && <Skeleton label="Loading companies" lines={6} />
      )}
      <AddCompany open={adding} onClose={() => setAdding(false)} loads={loads} />
    </Page>
  )
}
