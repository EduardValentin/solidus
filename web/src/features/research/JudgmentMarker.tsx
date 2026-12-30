import { useContext, useState } from 'react'

import type { JudgmentItem } from '../../api/research.ts'
import type { Run } from '../../api/runs.ts'
import { Dialog, InDialog } from '../../ui/Dialog.tsx'
import { Status } from '../../ui/Status.tsx'
import { Workspace } from '../company/workspace.ts'
import { useIsWide } from '../../ui/useIsPhone.ts'
import { VisuallyHidden } from '../../ui/VisuallyHidden.tsx'
import { JudgmentDetail } from './JudgmentDetail.tsx'
import { LEVEL_WORDS } from './levels.ts'

type Props = { ticker: string; judgment: JudgmentItem; onStarted?: (run: Run) => void }

export function JudgmentMarker({ ticker, judgment, onStarted }: Props) {
  const desk = useContext(Workspace)
  const wide = useIsWide()
  const nested = useContext(InDialog)
  const [open, setOpen] = useState(false)
  const { level, title } = judgment
  if (!level) return null

  return (
    <>
      <Status
        status={level}
        onOpen={() => wide && !nested && desk ? desk.inspect(judgment) : setOpen(true)}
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
