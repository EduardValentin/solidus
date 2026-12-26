import { Ellipsis } from 'lucide-react'
import { useState } from 'react'

import type { ResearchItem } from '../../api/research.ts'
import type { Run } from '../../api/runs.ts'
import { IconButton } from '../../ui/Button.tsx'
import { Menu } from '../../ui/Menu.tsx'
import { useMediaQuery } from '../../ui/useMediaQuery.ts'
import { JUDGE_AGAIN, JudgeAgain } from './JudgeAgain.tsx'
import { JudgeAgainDialog } from './JudgeAgainDialog.tsx'
import { ResearchAction } from './ResearchAction.tsx'
import { ResearchDialog, researchLabel } from './ResearchDialog.tsx'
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
  const phone = useMediaQuery('(max-width: 760px)')
  const [asked, setAsked] = useState<'research' | 'judgment'>()
  const { unavailable } = useResearchWork(ticker)
  const close = () => setAsked(undefined)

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
          { label: researchLabel(researched), disabled: unavailable, onSelect: () => setAsked('research') },
          ...(researched
            ? [{ label: JUDGE_AGAIN, disabled: unavailable, onSelect: () => setAsked('judgment') }]
            : []),
        ]}
      />
      {asked === 'research' && <ResearchDialog {...{ ticker, researched, onStarted }} onClose={close} />}
      {asked === 'judgment' && <JudgeAgain {...{ ticker, items, onStarted }} onClose={close} />}
    </>
  )
}
