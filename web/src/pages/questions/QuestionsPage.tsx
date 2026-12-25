import { useParams } from 'react-router'

import { PageHeading } from '../../app/PageHeading.tsx'
import { QuestionHistory } from '../../features/thread/QuestionHistory.tsx'

export function QuestionsPage() {
  const ticker = useParams().ticker!.toUpperCase()

  return (
    <div className="mx-auto max-w-reading">
      <PageHeading title={`${ticker} questions`} />
      <QuestionHistory key={ticker} ticker={ticker} />
    </div>
  )
}
