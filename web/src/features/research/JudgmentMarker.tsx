import { useState } from 'react'

import type { JudgmentItem } from '../../api/research.ts'
import type { Run } from '../../api/runs.ts'
import { Button } from '../../ui/Button.tsx'
import { Dialog } from '../../ui/Dialog.tsx'
import { VisuallyHidden } from '../../ui/VisuallyHidden.tsx'
import { JudgmentDetail } from './JudgmentDetail.tsx'
import { LevelBadge } from './LevelBadge.tsx'

type Props = { ticker: string; judgment: JudgmentItem; onStarted?: (run: Run) => void }

export function JudgmentMarker({ ticker, judgment, onStarted }: Props) {
  const [open, setOpen] = useState(false)
  if (!judgment.level) return null

  return (
    <>
      <Button variant="plain" onClick={() => setOpen(true)} aria-haspopup="dialog">
        <LevelBadge level={judgment.level} />{' '}
        <VisuallyHidden>judgment of {judgment.title}</VisuallyHidden>
      </Button>
      <Dialog open={open} title={judgment.title} onClose={() => setOpen(false)}>
        <JudgmentDetail
          ticker={ticker}
          judgment={judgment}
          onStarted={(run) => {
            setOpen(false)
            onStarted?.(run)
          }}
        />
      </Dialog>
    </>
  )
}
