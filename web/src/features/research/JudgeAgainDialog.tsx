import { useState } from 'react'

import type { ResearchItem } from '../../api/research.ts'
import type { Run } from '../../api/runs.ts'
import { JUDGE_AGAIN, JudgeAgain } from './JudgeAgain.tsx'
import { RequestButton } from './RequestButton.tsx'

type Props = { ticker: string; items: ResearchItem[]; onStarted?: (run: Run) => void }

export function JudgeAgainDialog({ ticker, items, onStarted }: Props) {
  const [asking, setAsking] = useState(false)

  return (
    <>
      <RequestButton ticker={ticker} label={JUDGE_AGAIN} onClick={() => setAsking(true)} />
      {asking && <JudgeAgain {...{ ticker, items, onStarted }} onClose={() => setAsking(false)} />}
    </>
  )
}
