import { useState } from 'react'

import type { JudgmentItem } from '../../api/research.ts'
import type { Run } from '../../api/runs.ts'
import { Dialog } from '../../ui/Dialog.tsx'
import { Status } from '../../ui/Status.tsx'
import { VisuallyHidden } from '../../ui/VisuallyHidden.tsx'
import { JudgmentDetail } from './JudgmentDetail.tsx'
import { LEVEL_WORDS } from './levels.ts'

type Props = { ticker: string; judgment: JudgmentItem; onStarted?: (run: Run) => void }

export function JudgmentMarker({ ticker, judgment, onStarted }: Props) {
  const [open, setOpen] = useState(false)
  const { level, title } = judgment
  if (!level) return null

  return (
    <>
      <Status
        status={level}
        onOpen={() => setOpen(true)}
        label={
          <>
            {LEVEL_WORDS[level]}{' '}
            <VisuallyHidden>judgment of {title}</VisuallyHidden>
          </>
        }
      />
      <Dialog open={open} title={title} onClose={() => setOpen(false)}>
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
