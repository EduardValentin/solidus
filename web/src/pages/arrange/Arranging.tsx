import { useEffect, useRef, useState } from 'react'

import { ApiError } from '../../api/client.ts'
import type { Level } from '../../api/panels.ts'
import type { Template } from '../../api/templates.ts'
import { LEVELS, levelIndex } from '../../panels/frame/levels.ts'
import { Button } from '../../ui/Button.tsx'
import { counted } from '../../ui/format.ts'
import { Notice } from '../../ui/Notice.tsx'
import { VisuallyHidden } from '../../ui/VisuallyHidden.tsx'
import { HiddenPanels } from './HiddenPanels.tsx'
import { PanelEditor } from './PanelEditor.tsx'
import { PanelList } from './PanelList.tsx'
import { useArrangementDraft, type DraftPanel, type DraftStart } from './useArrangementDraft.ts'
import { useSaveArrangement } from './useSaveArrangement.ts'

type Props = {
  ticker: string
  start: DraftStart
  /** The template being arranged, when it is not the company's page. */
  template?: Pick<Template, 'id' | 'name' | 'companies'>
  onUnsaved: (unsaved: boolean) => void
}

/**
 * The arranging of one company's page or of its template, from the panels it was opened with. Its first part
 * stands beside the page's heading and the rest wraps below both.
 */
export function Arranging({ ticker, start, template, onUnsaved }: Props) {
  const draft = useArrangementDraft(start)
  const save = useSaveArrangement(ticker, template?.id)
  const done = template ? `Save for ${counted(template.companies.length, 'company', 'companies')}` : 'Done'
  const [picked, setPicked] = useState<number | null>(null)
  const [announced, announce] = useState('')
  const rest = useRef<HTMLDivElement>(null)
  // The row whose handle takes the focus once the draft is drawn, or the first Restore past the last row.
  const focusRow = useRef<number | null>(null)
  const selected = draft.shown.find((panel) => panel.id === picked) ?? draft.shown[0]

  useEffect(() => {
    if (focusRow.current === null) return
    const handles = rest.current!.querySelectorAll<HTMLElement>('[data-control="handle"]')
    const restore = rest.current!.querySelector<HTMLElement>('[data-control="restore"]')
    const target = handles[focusRow.current] ?? handles[handles.length - 1] ?? restore
    focusRow.current = null
    target?.focus()
  })

  useEffect(() => onUnsaved(draft.unsaved), [onUnsaved, draft.unsaved])

  /** What deleting the panel does; nothing when the panel can only be hidden. */
  function removalOf(panel: DraftPanel) {
    if (template) {
      const pages = counted(template.companies.length, 'company', 'companies')
      return `${template.name} and the pages of ${pages} lose this panel. It is deleted when you press ${done}.`
    }
    return panel.own ? 'This panel belongs to this company alone. It is deleted when you press Done.' : undefined
  }

  function takeOff(panel: DraftPanel, how: 'hide' | 'remove') {
    const index = draft.shown.indexOf(panel)
    const next = draft.shown[index + 1] ?? draft.shown[index - 1]
    draft[how](panel.id)
    setPicked(next?.id ?? null)
    focusRow.current = index
    announce(`${panel.title} ${how === 'hide' ? 'hidden' : 'deleted'}`)
  }

  function restore(id: number) {
    draft.restore(id)
    setPicked(id)
    focusRow.current = draft.shown.length
    announce(`${draft.hidden.find((panel) => panel.id === id)!.title} restored`)
  }

  function rename(panel: DraftPanel, title: string) {
    draft.rename(panel.id, title)
    announce(`Renamed to ${title}`)
  }

  function setLevel(panel: DraftPanel, level: Level) {
    draft.setLevel(panel.id, level)
    announce(`${panel.title} · ${LEVELS[levelIndex(level)].name}`)
  }

  function reset() {
    draft.reset()
    announce('Default order and detail levels restored')
  }

  return (
    <>
      <div className="flex gap-9">
        {!template && <Button onClick={reset}>Reset</Button>}
        <Button disabled={save.saving} onClick={() => save.done(draft.changes(), draft.markSaved)}>
          {done}
        </Button>
      </div>
      <div ref={rest} className="w-full">
        {save.error && <Refusal error={save.error} />}
        <Notice>
          Drag a handle to move a panel. On touch, hold first. Use ↑ and ↓ to move one place. Select a handle to edit.
        </Notice>
        <PanelList
          panels={draft.shown}
          selected={selected?.id ?? null}
          onSelect={setPicked}
          onMove={draft.move}
          announce={announce}
        />
        {selected && (
          <PanelEditor
            key={selected.id}
            panel={selected}
            removal={removalOf(selected)}
            onRename={(title) => rename(selected, title)}
            onLevel={(level) => setLevel(selected, level)}
            onHide={() => takeOff(selected, 'hide')}
            onDelete={() => takeOff(selected, 'remove')}
          />
        )}
        {!template && <HiddenPanels panels={draft.hidden} onRestore={restore} />}
        <VisuallyHidden>
          <span aria-live="polite">{announced}</span>
        </VisuallyHidden>
      </div>
    </>
  )
}

function Refusal({ error }: { error: Error }) {
  const reasons = error instanceof ApiError ? error.reasons : []
  return (
    <Notice role="alert" tone="concern">
      <p className="mb-8">The arrangement could not be saved{reasons.length === 0 && `: ${error.message}`}</p>
      {reasons.length > 0 && (
        <ul>
          {reasons.map((reason) => (
            <li key={reason}>{reason}</li>
          ))}
        </ul>
      )}
    </Notice>
  )
}
