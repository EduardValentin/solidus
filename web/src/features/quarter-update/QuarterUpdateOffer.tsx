import type { Ref } from 'react'

import { useQuarterUpdate } from '../../api/quarterUpdate.ts'
import { useActiveRuns } from '../../api/runs.ts'
import { Button } from '../../ui/Button.tsx'
import { Notice } from '../../ui/Notice.tsx'
import { updateTitle } from './request.ts'

type Props = { ticker: string; open: boolean; onToggle: () => void; ref?: Ref<HTMLButtonElement> }

/** Offers the update for a new quarter; nothing when none is offered or a run of the company waits or works. */
export function QuarterUpdateOffer({ ticker, open, onToggle, ref }: Props) {
  const { data: update } = useQuarterUpdate(ticker)
  const { data: active } = useActiveRuns(ticker)
  if (!update?.offered || active?.length !== 0) return null

  return (
    <Notice
      action={
        <Button variant="plain" ref={ref} aria-expanded={open} onClick={onToggle}>
          {updateTitle(update)}
        </Button>
      }
    >
      The research can be brought up to {update.quarter ?? update.period_end}.
    </Notice>
  )
}
