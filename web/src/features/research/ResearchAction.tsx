import type { Run } from '../../api/runs.ts'
import { useRunAsk } from '../runs/useRunAsk.tsx'
import { RequestButton } from './RequestButton.tsx'
import { researchLabel, researchRun } from './researchRun.ts'

type Props = { ticker: string; researched: boolean; onStarted?: (run: Run) => void }

export function ResearchAction({ ticker, researched, onStarted }: Props) {
  const { ask, dialog } = useRunAsk(onStarted)

  return (
    <>
      <RequestButton
        ticker={ticker}
        label={researchLabel(researched)}
        onClick={() => ask(researchRun(ticker, researched))}
      />
      {dialog}
    </>
  )
}
