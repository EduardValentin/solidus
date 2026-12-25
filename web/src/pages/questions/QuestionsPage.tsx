import { Link, useParams } from 'react-router'

import { useCompanies } from '../../api/companies.ts'
import { PageHeading } from '../../app/PageHeading.tsx'
import { QuestionHistory } from '../../features/thread/QuestionHistory.tsx'
import { Button } from '../../ui/Button.tsx'
import { linkStyle } from '../../ui/linkStyle.ts'
import { Notice } from '../../ui/Notice.tsx'
import { Spinner } from '../../ui/Spinner.tsx'

export function QuestionsPage() {
  const ticker = useParams().ticker!.toUpperCase()
  const { data, error, refetch } = useCompanies()
  const company = data?.find((each) => each.ticker === ticker)

  return (
    <div className="mx-auto max-w-reading">
      <PageHeading title={`${company?.name ?? ticker} questions`} />
      {company?.loaded_at ? (
        <QuestionHistory key={ticker} ticker={ticker} />
      ) : data ? (
        <Notice>
          {ticker} is not loaded. Add it on{' '}
          <Link to="/" className={linkStyle}>
            Companies
          </Link>
          , then ask about it here.
        </Notice>
      ) : error ? (
        <Notice role="alert" tone="concern">
          <p className="mb-8">The company could not be read: {error.message}</p>
          <Button onClick={() => refetch()}>Try again</Button>
        </Notice>
      ) : (
        <Notice>
          <Spinner label="Loading questions" />
        </Notice>
      )}
    </div>
  )
}
