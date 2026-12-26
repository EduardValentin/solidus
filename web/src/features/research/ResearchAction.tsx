import { useState } from 'react'

import type { Run } from '../../api/runs.ts'
import { RequestButton } from './RequestButton.tsx'
import { ResearchDialog, researchLabel } from './ResearchDialog.tsx'

type Props = { ticker: string; researched: boolean; onStarted?: (run: Run) => void }

export function ResearchAction({ ticker, researched, onStarted }: Props) {
  const [asking, setAsking] = useState(false)

  return (
    <>
      <RequestButton ticker={ticker} label={researchLabel(researched)} onClick={() => setAsking(true)} />
      {asking && <ResearchDialog {...{ ticker, researched, onStarted }} onClose={() => setAsking(false)} />}
    </>
  )
}
