import { useState } from 'react'

import type { Panel, PanelData } from '../../api/panels.ts'
import { Button } from '../../ui/Button.tsx'
import { Dialog } from '../../ui/Dialog.tsx'
import { VisuallyHidden } from '../../ui/VisuallyHidden.tsx'
import { FigureExplanationContent, type ExplainedFigureRef } from './FigureExplanationContent.tsx'
import { PanelExplanation } from './PanelExplanation.tsx'
import { TermExplanation } from './TermExplanation.tsx'

export type ExplainTarget =
  | ({ kind: 'figure' } & ExplainedFigureRef)
  | { kind: 'term'; entryKind: string; key: string }
  | { kind: 'panel'; ticker: string; panel: Panel; data: PanelData | undefined }

/** A button that explains its target in a dialog; nothing is read before it opens. */
export function ExplainControl({ label, target }: { label: string; target: ExplainTarget }) {
  const [open, setOpen] = useState(false)

  return (
    <>
      <Button variant="plain" className="text-accent" aria-haspopup="dialog" onClick={() => setOpen(true)}>
        <span aria-hidden="true">ⓘ</span>
        <VisuallyHidden>Explain {label}</VisuallyHidden>
      </Button>
      {open && (
        <Dialog open title={label} onClose={() => setOpen(false)}>
          <Content target={target} title={label} />
        </Dialog>
      )}
    </>
  )
}

function Content({ target, title }: { target: ExplainTarget; title: string }) {
  if (target.kind === 'term') return <TermExplanation entryKind={target.entryKind} entryKey={target.key} />
  if (target.kind === 'panel') return <PanelExplanation ticker={target.ticker} panel={target.panel} data={target.data} />
  const { ticker, figure, periodType } = target
  return <FigureExplanationContent ticker={ticker} figure={figure} periodType={periodType} named={title} />
}
