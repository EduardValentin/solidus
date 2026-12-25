import { useState, type KeyboardEvent } from 'react'

import type { Panel, PanelData } from '../../api/panels.ts'
import { FigureExplanationContent, type ExplainedFigureRef } from './FigureExplanationContent.tsx'
import { PanelExplanation } from './PanelExplanation.tsx'
import { TermExplanation } from './TermExplanation.tsx'

export type ExplainTarget =
  | ({ kind: 'figure' } & ExplainedFigureRef)
  | { kind: 'term'; entryKind: string; key: string }
  | { kind: 'panel'; ticker: string; panel: Panel; data: PanelData | undefined }

/** An inline disclosure that explains its target; nothing is read before it opens. */
export function ExplainControl({ label, target }: { label: string; target: ExplainTarget }) {
  const [opened, setOpened] = useState(false)

  function closeOnEscape(event: KeyboardEvent<HTMLDetailsElement>) {
    const disclosure = event.currentTarget
    if (event.key !== 'Escape' || !disclosure.open) return
    event.preventDefault()
    event.stopPropagation()
    disclosure.open = false
    disclosure.querySelector('summary')?.focus()
  }

  return (
    // eslint-disable-next-line jsx-a11y-x/no-noninteractive-element-interactions
    <details
      onToggle={(event) => setOpened(event.currentTarget.open)}
      onKeyDown={closeOnEscape}
      className="mb-14 min-w-0 rounded-panel border border-border bg-panel px-22 text-left open:pb-22 max-tablet:px-14 max-tablet:open:pb-14"
    >
      <summary className="py-12 font-heading [details[open]>&]:mb-8">
        <span aria-hidden="true">ⓘ</span> Explain {label}
      </summary>
      {opened && <Content target={target} />}
    </details>
  )
}

function Content({ target }: { target: ExplainTarget }) {
  if (target.kind === 'term') return <TermExplanation entryKind={target.entryKind} entryKey={target.key} />
  if (target.kind === 'panel') return <PanelExplanation ticker={target.ticker} panel={target.panel} data={target.data} />
  return <FigureExplanationContent ticker={target.ticker} figure={target.figure} periodType={target.periodType} />
}
