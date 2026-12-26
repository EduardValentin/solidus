import { useEffect, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import { useLocation } from 'react-router'

import { ApiError } from '../../api/client.ts'
import type { Level, Tab } from '../../api/panels.ts'
import type { Template } from '../../api/templates.ts'
import { LEVELS, levelIndex } from '../../panels/frame/levels.ts'
import { Button } from '../../ui/Button.tsx'
import { Dialog } from '../../ui/Dialog.tsx'
import { Select } from '../../ui/Field.tsx'
import { counted } from '../../ui/format.ts'
import { Notice } from '../../ui/Notice.tsx'
import { Panel } from '../../ui/Panel.tsx'
import { State } from '../../ui/State.tsx'
import { useMediaQuery } from '../../ui/useMediaQuery.ts'
import { VisuallyHidden } from '../../ui/VisuallyHidden.tsx'
import { tabNamed, tabsOf } from '../company/pageTabs.ts'
import { HiddenPanels } from './HiddenPanels.tsx'
import { PanelEditor } from './PanelEditor.tsx'
import { PanelList } from './PanelList.tsx'
import { TabOptions } from './TabOptions.tsx'
import { onTab, useArrangementDraft, type DraftPanel, type DraftStart } from './useArrangementDraft.ts'
import { useSaveArrangement } from './useSaveArrangement.ts'

type Props = {
  ticker: string
  start: DraftStart
  /** The template being arranged, when it is not the company's page. */
  template?: Pick<Template, 'id' | 'name' | 'companies'>
  onUnsaved: (unsaved: boolean) => void
  /** Where Reset and Done stand, beside the page's title. */
  actions: HTMLElement | null
}

/**
 * The arranging of one company's page or of its template, from the panels it was opened with. It stands in the
 * page's two columns: the list in the first, the picked panel's editor in the second.
 */
export function Arranging({ ticker, start, template, onUnsaved, actions }: Props) {
  const draft = useArrangementDraft(start)
  const save = useSaveArrangement(ticker, template?.id)
  const done = template ? `Save for ${counted(template.companies.length, 'company', 'companies')}` : 'Done'
  const [announced, announce] = useState('')
  const { hash } = useLocation()
  const [picked, setPicked] = useState<number | null>(() =>
    template ? null : start.panels.find((panel) => '#panel-' + panel.id === hash)?.id ?? null,
  )
  const [tab, setTab] = useState<Tab>(() => tabNamed(tabsOf(start), hash)?.key ?? start.tabs[0].key)
  const rest = useRef<HTMLDivElement>(null)
  // The row whose handle takes the focus once the draft is drawn, or the first Restore past the last row.
  // With neither on the page, the focus goes to the tab chooser.
  const focusRow = useRef<number | null>(null)
  const sheet = useMediaQuery('(max-width: 760px)')
  const [editing, setEditing] = useState(() => sheet && picked !== null)
  const focusAfterSheet = useRef<HTMLElement | null>(null)
  const rows = onTab(draft.shown, tab)
  const selected = rows.find((panel) => panel.id === picked) ?? rows[0]

  useEffect(() => {
    if (focusRow.current === null) return
    const handles = rest.current!.querySelectorAll<HTMLElement>('[data-control="handle"]')
    const restore = rest.current!.querySelector<HTMLElement>('[data-control="restore"]')
    const chooser = rest.current!.querySelector<HTMLElement>('[data-control="tab"]')
    const target = handles[focusRow.current] ?? handles[handles.length - 1] ?? restore ?? chooser
    focusRow.current = null
    focusAfterSheet.current = target ?? null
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
    const index = rows.indexOf(panel)
    const next = rows[index + 1] ?? rows[index - 1]
    draft[how](panel.id)
    setEditing(false)
    setPicked(next?.id ?? null)
    focusRow.current = index
    announce(`${panel.title} ${how === 'hide' ? 'hidden' : 'deleted'}`)
  }

  function restore(id: number) {
    const panel = draft.hidden.find((each) => each.id === id)!
    draft.restore(id)
    setTab(panel.tab)
    setPicked(id)
    focusRow.current = onTab(draft.shown, panel.tab).length
    announce(`${panel.title} restored`)
  }

  function open(id: number) {
    setPicked(id)
    focusAfterSheet.current = null
    setEditing(true)
  }

  function moveToTab(panel: DraftPanel, to: Tab) {
    draft.moveToTab(panel.id, to)
    setTab(to)
    setPicked(panel.id)
    announce(`${panel.title} moved to ${start.tabs.find((each) => each.key === to)!.label}`)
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
    announce('Default tabs, order and detail levels restored')
  }

  const editor = selected && (
    <PanelEditor
      key={selected.id}
      panel={selected}
      tabs={start.tabs}
      onTab={(to) => moveToTab(selected, to)}
      removal={removalOf(selected)}
      onRename={(title) => rename(selected, title)}
      onLevel={(level) => setLevel(selected, level)}
      onHide={() => takeOff(selected, 'hide')}
      onDelete={() => takeOff(selected, 'remove')}
    />
  )

  return (
    <>
      {actions &&
        createPortal(
          <>
            {!template && <Button onClick={reset}>Reset</Button>}
            <Button
              variant="primary"
              pending={save.saving}
              onClick={() => save.done(draft.changes(), draft.markSaved, tab)}
            >
              {done}
            </Button>
          </>,
          actions,
        )}
      <div ref={rest} className="grid min-w-0 content-start gap-4 medium:col-span-7 medium:col-start-1">
        {save.error && <Refusal error={save.error} />}
        <Select
          label="Subject"
          data-control="tab"
          value={tab}
          onChange={(event) => setTab(event.target.value as Tab)}
        >
          <TabOptions tabs={start.tabs} />
        </Select>
        {rows.length === 0 ? (
          <State kind="empty">No panel is on this subject.</State>
        ) : (
          <PanelList
            panels={rows}
            selected={sheet && !editing ? null : selected?.id ?? null}
            onSelect={setPicked}
            onOpen={open}
            onMove={draft.move}
            announce={announce}
          />
        )}
        {!template && <HiddenPanels panels={draft.hidden} onRestore={restore} />}
        <VisuallyHidden>
          <span aria-live="polite">{announced}</span>
        </VisuallyHidden>
      </div>
      {selected &&
        (sheet ? (
          <Dialog
            open={editing}
            title={selected.title}
            onClose={() => setEditing(false)}
            finalFocus={() => focusAfterSheet.current ?? true}
          >
            {editor}
          </Dialog>
        ) : (
          <aside className="sticky top-4 self-start medium:col-span-5 medium:col-start-8 medium:row-span-2 medium:row-start-1">
            <Panel title={selected.title}>{editor}</Panel>
          </aside>
        ))}
    </>
  )
}

function Refusal({ error }: { error: Error }) {
  const reasons = error instanceof ApiError ? error.reasons : []
  return (
    <Notice role="alert" tone="concern">
      <p>The arrangement could not be saved{reasons.length === 0 && `: ${error.message}`}</p>
      {reasons.length > 0 && (
        <ul className="list-disc pl-5">
          {reasons.map((reason) => (
            <li key={reason}>{reason}</li>
          ))}
        </ul>
      )}
    </Notice>
  )
}
