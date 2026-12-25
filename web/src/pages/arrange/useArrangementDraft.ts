import { useState } from 'react'

import type { Arrangement, Layout, Level, PanelChange } from '../../api/panels.ts'

export type DraftPanel = { id: number; title: string; level: Level; own: boolean }
export type ArrangementChanges = { arrangement: Arrangement | null; removed: number[] }
export type ArrangementDraft = ReturnType<typeof useArrangementDraft>

type Draft = { shown: DraftPanel[]; hidden: DraftPanel[]; removed: number[]; reset: boolean }

/** How the owner is arranging the page, starting from the layout as first given. Nothing is saved here. */
export function useArrangementDraft(layout: Layout) {
  const [read] = useState(layout)
  const [draft, setDraft] = useState(() => draftOf(read))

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
    reset: () => setDraft((now) => atDefaults(now, read)),
    changes: () => changesBetween(read, draft),
  }
}

const only = (panels: DraftPanel[], id: number) => panels.filter((panel) => panel.id === id)
const without = (panels: DraftPanel[], id: number) => panels.filter((panel) => panel.id !== id)

function draftOf(layout: Layout): Draft {
  return {
    shown: layout.panels.map(({ id, title, level, origin }) => ({ id, title, level, own: origin === 'company' })),
    hidden: layout.hidden.map(({ id, key, title, level }) => ({ id, title: title ?? key, level, own: false })),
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

function atDefaults(draft: Draft, { defaults }: Layout): Draft {
  const arrange = (panels: DraftPanel[]) =>
    defaults.flatMap(({ id, level }) => only(panels, id).map((panel) => ({ ...panel, level })))
  return { ...draft, shown: arrange(draft.shown), hidden: arrange(draft.hidden), reset: true }
}

/** What differs from the layout that was read, or from the defaults once the page was reset. */
function changesBetween(read: Layout, draft: Draft): ArrangementChanges {
  const before = draftOf(read)
  const start = draft.reset ? atDefaults(before, read) : before
  const startOrder = (draft.reset ? read.defaults : read.panels).map(({ id }) => id)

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
