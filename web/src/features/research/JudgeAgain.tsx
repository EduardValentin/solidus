import { useId, useState, type FormEvent } from 'react'

import type { ResearchItem } from '../../api/research.ts'
import type { Run } from '../../api/runs.ts'
import { Button } from '../../ui/Button.tsx'
import { Dialog } from '../../ui/Dialog.tsx'
import { Select } from '../../ui/Field.tsx'
import { StartRunDialog } from '../runs/StartRunDialog.tsx'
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
  const [confirming, setConfirming] = useState(false)
  const [picked, setPicked] = useState<string>()
  const form = useId()
  const judgments = standardJudgments(items).toSorted(
    (first, second) => Number(second.needs_renewal) - Number(first.needs_renewal),
  )
  const chosen = judgments.find((each) => each.item === picked) ?? judgments[0]
  if (!chosen) return null

  const choose = (submit: FormEvent) => {
    submit.preventDefault()
    setPicked(chosen.item)
    setConfirming(true)
  }

  if (confirming) {
    return (
      <StartRunDialog
        title={JUDGE_AGAIN}
        sentence={judgeSentence(chosen.title)}
        kind="judgment"
        company={ticker}
        request={{ target: targetOf(chosen.item) }}
        onStarted={(run) => {
          onClose()
          onStarted?.(run)
        }}
        onClose={onClose}
      />
    )
  }

  return (
    <Dialog
      open
      title={JUDGE_AGAIN}
      onClose={onClose}
      footer={
        <Button type="submit" variant="primary" form={form}>
          Continue
        </Button>
      }
    >
      <form id={form} onSubmit={choose}>
        <Select label="Judgment" value={chosen.item} onChange={(change) => setPicked(change.target.value)}>
          {judgments.map((each) => (
            <option key={each.item} value={each.item}>
              {each.title}
            </option>
          ))}
        </Select>
      </form>
    </Dialog>
  )
}
