import { PageHeading } from '../../app/PageHeading.tsx'
import { useCompanies } from '../../api/companies.ts'
import { Button } from '../../ui/Button.tsx'
import { Notice } from '../../ui/Notice.tsx'
import { Spinner } from '../../ui/Spinner.tsx'
import { AddCompany } from './AddCompany.tsx'
import { CompanyTable } from './CompanyTable.tsx'

export function HomePage() {
  return (
    <div className="mx-auto max-w-reading">
      <PageHeading title="Companies" />
      <CompanyList />
      <AddCompany />
    </div>
  )
}

function CompanyList() {
  const { data, error, refetch } = useCompanies()

  if (data?.length === 0) return <Notice>No company yet. Add one below.</Notice>
  if (data) return <CompanyTable companies={data} />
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
