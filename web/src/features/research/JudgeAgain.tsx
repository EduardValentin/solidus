import { useState } from 'react'

import type { ResearchItem } from '../../api/research.ts'
import type { Run } from '../../api/runs.ts'
import { Select } from '../../ui/Field.tsx'
import { FormDialog } from '../../ui/FormDialog.tsx'
import { useRunAsk } from '../runs/useRunAsk.tsx'
import { targetOf } from './anchors.ts'
import { judgeSentence } from './judgeSentence.ts'
import { standardJudgments } from './standardJudgments.ts'

export const JUDGE_AGAIN = 'Judge again'

type Props = { ticker: string; items: ResearchItem[]; onStarted?: (run: Run) => void; onClose: () => void }

/**
 * Asks which standard judgment to make again, those that need renewal first, and then for the run's budget. The
 * caller mounts it while it is asked for.
 */
export function JudgeAgain({ ticker, items, onStarted, onClose }: Props) {
  const { ask, dialog: confirmation } = useRunAsk(onStarted, onClose)
  const [picked, setPicked] = useState<string>()
  const judgments = standardJudgments(items).toSorted(
    (first, second) => Number(second.needs_renewal) - Number(first.needs_renewal),
  )
  const chosen = judgments.find((each) => each.item === picked) ?? judgments[0]
  if (!chosen) return null

  const choose = () => {
    setPicked(chosen.item)
    ask({
      title: JUDGE_AGAIN,
      sentence: judgeSentence(chosen.title),
      kind: 'judgment',
      company: ticker,
      request: { target: targetOf(chosen.item) },
    })
  }

  if (confirmation) return confirmation

  return (
    <FormDialog title={JUDGE_AGAIN} action="Continue" onClose={onClose} onSubmit={choose} pending={false} error={null}>
      <Select label="Judgment" value={chosen.item} onChange={(change) => setPicked(change.target.value)}>
        {judgments.map((each) => (
          <option key={each.item} value={each.item}>
            {each.title}
          </option>
        ))}
      </Select>
    </FormDialog>
  )
}
