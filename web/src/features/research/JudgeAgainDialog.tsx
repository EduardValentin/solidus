import { useState, type SyntheticEvent } from 'react'

import type { ResearchItem } from '../../api/research.ts'
import type { Run } from '../../api/runs.ts'
import { Button } from '../../ui/Button.tsx'
import { Dialog } from '../../ui/Dialog.tsx'
import { Select } from '../../ui/Select.tsx'
import { StartRunDialog } from '../runs/StartRunDialog.tsx'
import { targetOf } from './anchors.ts'
import { judgeSentence } from './judgeSentence.ts'
import { RequestButton } from './RequestButton.tsx'

const LABEL = 'Judge again'

/** The nine standard judgments are those of a statement; those that need renewal come first. */
const standardJudgments = (items: ResearchItem[]) =>
  items
    .filter((item) => item.kind === 'judgment' && targetOf(item.item).startsWith('statement:'))
    .toSorted((first, second) => Number(second.needs_renewal) - Number(first.needs_renewal))

type Props = { ticker: string; items: ResearchItem[]; onStarted?: (run: Run) => void }

/** Asks which standard judgment to make again, and then for the run's budget. */
export function JudgeAgainDialog({ ticker, items, onStarted }: Props) {
  const [step, setStep] = useState<'closed' | 'choosing' | 'confirming'>('closed')
  const [picked, setPicked] = useState<string>()
  const judgments = standardJudgments(items)
  const chosen = judgments.find((each) => each.item === picked) ?? judgments[0]
  const close = () => setStep('closed')

  const choose = (submit: SyntheticEvent) => {
    submit.preventDefault()
    setPicked(chosen?.item)
    setStep('confirming')
  }

  return (
    <>
      <RequestButton
        ticker={ticker}
        label={LABEL}
        onClick={() => {
          setPicked(undefined)
          setStep('choosing')
        }}
      />
      {step === 'choosing' && chosen && (
        <Dialog open title={LABEL} onClose={close}>
          <form onSubmit={choose}>
            <Select label="Judgment" value={chosen.item} onChange={(change) => setPicked(change.target.value)}>
              {judgments.map((each) => (
                <option key={each.item} value={each.item}>
                  {each.title}
                </option>
              ))}
            </Select>
            <Button type="submit" className="mt-14">
              Continue
            </Button>
          </form>
        </Dialog>
      )}
      {step === 'confirming' && chosen && (
        <StartRunDialog
          title={LABEL}
          sentence={judgeSentence(chosen.title)}
          kind="judgment"
          company={ticker}
          request={{ target: targetOf(chosen.item) }}
          onStarted={(run) => {
            close()
            onStarted?.(run)
          }}
          onClose={close}
        />
      )}
    </>
  )
}
