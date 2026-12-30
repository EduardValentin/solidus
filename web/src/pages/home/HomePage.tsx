import { Search } from 'lucide-react'
import { createPortal } from 'react-dom'
import { useContext, useRef, useState } from 'react'

import { useCompanies } from '../../api/companies.ts'
import { useProjections } from '../../api/projections.ts'
import { MastheadSlot, MastheadAction } from '../../ui/Masthead.tsx'
import { ListRow, RecordList } from '../../ui/ListRow.tsx'
import { Page } from '../../ui/Page.tsx'
import { ReadFailure } from '../../ui/ReadState.tsx'
import { Skeleton, State } from '../../ui/State.tsx'
import { useReturnFocus } from '../../ui/useReturnFocus.ts'
import { SearchDialog } from '../../features/company/SearchDialog.tsx'
import { CompanyTable } from './CompanyTable.tsx'
import { LoadProgress } from '../../features/companies/LoadProgress.tsx'
import { useLoads } from '../../features/companies/useLoads.ts'

// The most the service gives in one answer.
const EVERY_PROJECTION = 200

export function HomePage() {
  const { data, error, refetch } = useCompanies()
  // Only adds a column, so the list neither waits for it nor fails with it.
  const projections = useProjections({ limit: EVERY_PROJECTION }).data?.pages[0].projections
  const [finding, setFinding] = useState(false)
  const loads = useLoads()
  const leaving = useReturnFocus('companies', data !== undefined)
  // Asked for here and not yet listed by the service: followed on the page once the dialog is closed.
  const unlisted = Object.values(loads.loads).filter(
    (load) => !data?.some((company) => company.ticker === load.match.ticker),
  )

  const host = useContext(MastheadSlot)
  const trigger = useRef<HTMLButtonElement>(null)
  const search = <MastheadAction label="Search companies" icon={Search} ref={trigger} onClick={() => setFinding(true)} />
  return (
    <Page title="Companies" actions={host ? createPortal(search, host) : search}>
      {error && <ReadFailure what="The companies" error={error} onRetry={refetch} retained={data !== undefined} />}
      {!finding && unlisted.length > 0 && (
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
        unlisted.length === 0 && <State kind="empty">No company yet. Search by name or ticker to get started.</State>
      ) : data ? (
        <CompanyTable companies={data} projections={projections} loads={loads} onFollow={leaving} />
      ) : (
        !error && <Skeleton label="Loading companies" lines={6} />
      )}
      {finding && <SearchDialog trigger={trigger} onClose={() => setFinding(false)} loads={loads} />}
    </Page>
  )
}
