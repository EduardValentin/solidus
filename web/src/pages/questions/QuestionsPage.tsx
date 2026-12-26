import { useParams } from 'react-router'

import { useCompany } from '../../api/companies.ts'
import { QuestionHistory } from '../../features/thread/QuestionHistory.tsx'
import { ButtonLink } from '../../ui/Button.tsx'
import { Notice } from '../../ui/Notice.tsx'
import { Reading } from '../../ui/Page.tsx'
import { Skeleton } from '../../ui/State.tsx'
import { CompanyFrame } from '../../features/company/CompanyFrame.tsx'

export function QuestionsPage() {
  const ticker = useParams().ticker!.toUpperCase()
  const { data: company, error } = useCompany(ticker)

  return (
    <CompanyFrame ticker={ticker} current="Questions">
      {company?.loaded_at ? (
        <Reading>
          <QuestionHistory key={ticker} ticker={ticker} />
        </Reading>
      ) : company ? (
        <Notice action={<ButtonLink to="/">Companies</ButtonLink>}>{ticker} is not loaded.</Notice>
      ) : (
        !error && <Skeleton label="Loading questions" lines={4} />
      )}
    </CompanyFrame>
  )
}
