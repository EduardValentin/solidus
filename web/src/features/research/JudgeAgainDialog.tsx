import type { ResearchItem } from '../../api/research.ts'
import type { Run } from '../../api/runs.ts'
import { JUDGE_AGAIN } from './JudgeAgain.tsx'
import { RequestButton } from './RequestButton.tsx'
import { useJudgeAgain } from './useJudgeAgain.tsx'

type Props = { ticker: string; items: ResearchItem[]; onStarted?: (run: Run) => void }

export function JudgeAgainDialog({ ticker, items, onStarted }: Props) {
  const { ask, dialog } = useJudgeAgain(ticker, items, onStarted)

  return (
    <>
      <RequestButton ticker={ticker} label={JUDGE_AGAIN} onClick={ask} />
      {dialog}
    </>
  )
}
