import { useState } from 'react'

import type { ResearchItem } from '../../api/research.ts'
import type { Run } from '../../api/runs.ts'
import { JudgeAgain } from './JudgeAgain.tsx'

/** `ask` opens the choice of the judgment to make again, and `dialog` is that choice, which the caller renders. */
export function useJudgeAgain(ticker: string, items: ResearchItem[], onStarted?: (run: Run) => void) {
  const [asking, setAsking] = useState(false)

  return {
    ask: () => setAsking(true),
    dialog: asking && <JudgeAgain {...{ ticker, items, onStarted }} onClose={() => setAsking(false)} />,
  }
}
