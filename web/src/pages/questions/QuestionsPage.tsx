import { useParams, useSearchParams } from 'react-router'

import { useCompany } from '../../api/companies.ts'
import { Questions } from '../../features/thread/Questions.tsx'
import { ButtonLink } from '../../ui/Button.tsx'
import { Notice } from '../../ui/Notice.tsx'
import { Reading } from '../../ui/Page.tsx'
import { Skeleton } from '../../ui/State.tsx'
import { CompanyFrame } from '../../features/company/CompanyFrame.tsx'

export function QuestionsPage() {
  const [params, setParams] = useSearchParams()
  const ticker = useParams().ticker!.toUpperCase()
  const { data: company, error } = useCompany(ticker)

  return (
    <CompanyFrame ticker={ticker} current="Questions">
      {company?.loaded_at ? (
        <Reading>
          <Questions
            key={ticker}
            ticker={ticker}
            scope={params.get('scope') === 'projection' ? 'projection' : 'company'}
            onChange={(scope) => {
              const next = new URLSearchParams(params)
              if (scope === 'projection') next.set('scope', scope)
              else next.delete('scope')
              setParams(next)
            }}
          />
        </Reading>
      ) : company ? (
        <Notice action={<ButtonLink to="/">Companies</ButtonLink>}>{ticker} is not loaded.</Notice>
      ) : (
        !error && <Skeleton label="Loading questions" lines={4} />
      )}
    </CompanyFrame>
  )
}
