import { Ellipsis } from 'lucide-react'
import type { ResearchItem } from '../../api/research.ts'
import type { Run } from '../../api/runs.ts'
import { IconButton } from '../../ui/Button.tsx'
import { Menu } from '../../ui/Menu.tsx'
import { useIsPhone } from '../../ui/useIsPhone.ts'
import { useRunAsk } from '../runs/useRunAsk.tsx'
import { JUDGE_AGAIN } from './JudgeAgain.tsx'
import { JudgeAgainDialog } from './JudgeAgainDialog.tsx'
import { ResearchAction } from './ResearchAction.tsx'
import { researchLabel, researchRun } from './researchRun.ts'
import { useJudgeAgain } from './useJudgeAgain.tsx'
import { useResearchWork } from './useResearchWork.ts'

type Props = {
  ticker: string
  items: ResearchItem[]
  researched: boolean
  judging: boolean
  onStarted: (run: Run) => void
}

/** What can be asked of a company's research: the shown view's request, or both behind one menu on a phone. */
export function ResearchControls({ ticker, items, researched, judging, onStarted }: Props) {
  const phone = useIsPhone()
  const judgeAgain = useJudgeAgain(ticker, items, onStarted)
  const research = useRunAsk(onStarted)
  const { unavailable } = useResearchWork(ticker)

  if (!phone) {
    return judging && researched ? (
      <JudgeAgainDialog {...{ ticker, items, onStarted }} />
    ) : (
      <ResearchAction {...{ ticker, researched, onStarted }} />
    )
  }

  return (
    <>
      <Menu
        title="Research actions"
        trigger={<IconButton icon={Ellipsis} label="Research actions" />}
        items={[
          { label: researchLabel(researched), unavailable, onSelect: () => research.ask(researchRun(ticker, researched)) },
          ...(researched
            ? [{ label: JUDGE_AGAIN, unavailable, onSelect: judgeAgain.ask }]
            : []),
        ]}
      />
      {research.dialog}
      {judgeAgain.dialog}
    </>
  )
}
