import { useState } from 'react'

import type { Arrangement, Layout, Level, PanelChange } from '../../api/panels.ts'

export type DraftPanel = { id: number; title: string; level: Level; own: boolean }
export type ArrangementChanges = { arrangement: Arrangement | null; removed: number[] }
export type ArrangementDraft = ReturnType<typeof useArrangementDraft>

/** The panels a draft starts from: a company's layout, or a template's own arrangement. */
export type DraftStart = Pick<Layout, 'panels' | 'hidden' | 'defaults'>

type Defaults = Layout['defaults']
type Draft = { shown: DraftPanel[]; hidden: DraftPanel[]; removed: number[]; reset: boolean }

/** How the owner is arranging the page, starting from the panels as first given. Nothing is saved here. */
export function useArrangementDraft(start: DraftStart) {
  const [defaults] = useState(start.defaults)
  const [saved, setSaved] = useState(() => draftOf(start))
  const [draft, setDraft] = useState(saved)

  const changes = changesBetween(saved, draft, defaults)

  return {
    shown: draft.shown,
    hidden: draft.hidden,
    move: (id: number, to: number) => setDraft((now) => moved(now, id, to)),
    setLevel: (id: number, level: Level) => setDraft((now) => changed(now, id, { level })),
    rename: (id: number, title: string) => setDraft((now) => changed(now, id, { title })),
    hide: (id: number) =>
      setDraft((now) => ({ ...now, shown: without(now.shown, id), hidden: [...now.hidden, ...only(now.shown, id)] })),
    restore: (id: number) =>
      setDraft((now) => ({ ...now, hidden: without(now.hidden, id), shown: [...now.shown, ...only(now.hidden, id)] })),
    remove: (id: number) =>
      setDraft((now) => ({ ...now, shown: without(now.shown, id), removed: [...now.removed, id] })),
    reset: () => setDraft((now) => atDefaults(now, defaults)),
    changes: () => changes,
    unsaved: changes.arrangement !== null || changes.removed.length > 0,
    /** Call it once this draft's changes are stored: later changes are then told from it. */
    markSaved: () => {
      setSaved({ ...draft, reset: false })
      setDraft((now) => ({ ...now, reset: now.reset && !draft.reset }))
    },
  }
}

const only = (panels: DraftPanel[], id: number) => panels.filter((panel) => panel.id === id)
const without = (panels: DraftPanel[], id: number) => panels.filter((panel) => panel.id !== id)

function draftOf(start: DraftStart): Draft {
  return {
    shown: start.panels.map(({ id, title, level, origin }) => ({ id, title, level, own: origin === 'company' })),
    hidden: start.hidden.map(({ id, key, title, level }) => ({ id, title: title ?? key, level, own: false })),
    removed: [],
    reset: false,
  }
}

function moved(draft: Draft, id: number, to: number): Draft {
  const shown = without(draft.shown, id)
  shown.splice(to, 0, ...only(draft.shown, id))
  return { ...draft, shown }
}

function changed(draft: Draft, id: number, change: Partial<DraftPanel>): Draft {
  const apply = (panels: DraftPanel[]) => panels.map((panel) => (panel.id === id ? { ...panel, ...change } : panel))
  return { ...draft, shown: apply(draft.shown), hidden: apply(draft.hidden) }
}

function atDefaults(draft: Draft, defaults: Defaults): Draft {
  const arrange = (panels: DraftPanel[]) =>
    defaults.flatMap(({ id, level }) => only(panels, id).map((panel) => ({ ...panel, level })))
  return { ...draft, shown: arrange(draft.shown), hidden: arrange(draft.hidden), reset: true }
}

/** What differs from what is saved, or from the defaults once the page was reset. */
function changesBetween(saved: Draft, draft: Draft, defaults: Defaults): ArrangementChanges {
  const start = draft.reset ? atDefaults(saved, defaults) : saved
  const startOrder = (draft.reset ? defaults : saved.shown).map(({ id }) => id)

  const order = draft.shown.map(({ id }) => id)
  const orderChanged = String(order) !== String(startOrder.filter((id) => order.includes(id)))
  const panels = [
    ...draft.shown.flatMap((panel) => panelChange(start, panel, false)),
    ...draft.hidden.flatMap((panel) => panelChange(start, panel, true)),
  ]

  const arrangement: Arrangement = {
    ...(draft.reset && { reset: true }),
    ...(orderChanged && { order }),
    ...(panels.length > 0 && { panels }),
  }
  return { arrangement: Object.keys(arrangement).length > 0 ? arrangement : null, removed: draft.removed }
}

function panelChange(start: Draft, panel: DraftPanel, hidden: boolean): PanelChange[] {
  const [wasHidden] = only(start.hidden, panel.id)
  const was = wasHidden ?? only(start.shown, panel.id)[0]
  const change: PanelChange = {
    panel_id: panel.id,
    ...(panel.level !== was.level && { level: panel.level }),
    ...(panel.title !== was.title && { title: panel.title }),
    ...(hidden !== Boolean(wasHidden) && { hidden }),
  }
  return Object.keys(change).length > 1 ? [change] : []
}
