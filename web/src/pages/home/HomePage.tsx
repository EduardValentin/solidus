import { Link } from 'react-router'

import { useProjections } from '../../api/projections.ts'
import { PageHeading } from '../../app/PageHeading.tsx'
import { useCompanies } from '../../api/companies.ts'
import { Button } from '../../ui/Button.tsx'
import { linkButtonStyle } from '../../ui/linkButtonStyle.ts'
import { Notice } from '../../ui/Notice.tsx'
import { Spinner } from '../../ui/Spinner.tsx'
import { AddCompany } from './AddCompany.tsx'
import { CompanyTable } from './CompanyTable.tsx'

export function HomePage() {
  return (
    <div className="mx-auto max-w-reading">
      <PageHeading
        title="Companies"
        action={
          <Link to="/projections" className={linkButtonStyle}>
            Projections
          </Link>
        }
      />
      <CompanyList />
      <AddCompany />
    </div>
  )
}

// The most the service gives in one answer.
const EVERY_PROJECTION = 200

function CompanyList() {
  const { data, error, refetch } = useCompanies()
  // Only adds a line to a row, so the list neither waits for it nor fails with it.
  const projections = useProjections({ limit: EVERY_PROJECTION }).data?.pages[0].projections

  if (data?.length === 0) return <Notice>No company yet. Add one below.</Notice>
  if (data) return <CompanyTable companies={data} projections={projections} />
  if (error)
    return (
      <Notice role="alert" tone="concern">
        <p className="mb-8">The companies could not be read: {error.message}</p>
        <Button onClick={() => refetch()}>Try again</Button>
      </Notice>
    )
  return (
    <Notice>
      <Spinner label="Loading companies" />
    </Notice>
  )
}
