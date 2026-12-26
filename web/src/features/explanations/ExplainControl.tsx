import { Info } from 'lucide-react'
import { useState, type ReactNode } from 'react'

import type { Panel, PanelData } from '../../api/panels.ts'
import { IconButton } from '../../ui/Button.tsx'
import { Dialog } from '../../ui/Dialog.tsx'
import { FigureExplanationContent, type ExplainedFigureRef } from './FigureExplanationContent.tsx'
import { PanelExplanation } from './PanelExplanation.tsx'
import { TermExplanation } from './TermExplanation.tsx'

export type ExplainTarget =
  | ({ kind: 'figure' } & ExplainedFigureRef)
  | { kind: 'term'; entryKind: string; key: string }
  | { kind: 'panel'; ticker: string; panel: Panel; data: PanelData | undefined }

/** A button that explains its target in a dialog; nothing is read before it opens. */
export function ExplainControl({
  label,
  target,
  action,
}: {
  label: string
  target: ExplainTarget
  action?: ReactNode
}) {
  const [open, setOpen] = useState(false)

  return (
    <>
      <IconButton label={'Explain ' + label} icon={Info} aria-haspopup="dialog" onClick={() => setOpen(true)} />
      {open && (
        <Dialog open title={label} footer={action} onClose={() => setOpen(false)}>
          <ExplanationContent target={target} title={label} />
        </Dialog>
      )}
    </>
  )
}

export function ExplanationContent({ target, title }: { target: ExplainTarget; title: string }) {
  if (target.kind === 'term') return <TermExplanation entryKind={target.entryKind} entryKey={target.key} />
  if (target.kind === 'panel')
    return <PanelExplanation ticker={target.ticker} panel={target.panel} data={target.data} />
  const { ticker, figure, periodType } = target
  return <FigureExplanationContent ticker={ticker} figure={figure} periodType={periodType} named={title} />
}
