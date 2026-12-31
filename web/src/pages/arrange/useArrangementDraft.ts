import { useState } from 'react'

import type { Arrangement, Layout, Level, Panel, PanelChange, Tab } from '../../api/panels.ts'

export type DraftPanel = { id: number; title: string; level: Level; tab: Tab; own: boolean; type?: Panel['type'] }
export type ArrangementChanges = { arrangement: Arrangement | null; removed: number[] }
export type ArrangementDraft = ReturnType<typeof useArrangementDraft>

/** The panels a draft starts from: a company's layout, or a template's own arrangement. */
export type DraftStart = Pick<Layout, 'tabs' | 'panels' | 'hidden' | 'defaults'>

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
    /** `to` counts among the panels of the same tab. */
    move: (id: number, to: number) => setDraft((now) => movedWithinTab(now, id, to)),
    moveToTab: (id: number, tab: Tab) => setDraft((now) => movedToTab(now, id, tab)),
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

export const onTab = <T extends { tab: Tab }>(panels: T[], tab: Tab) => panels.filter((panel) => panel.tab === tab)

const only = (panels: DraftPanel[], id: number) => panels.filter((panel) => panel.id === id)
const without = (panels: DraftPanel[], id: number) => panels.filter((panel) => panel.id !== id)

function draftOf(start: DraftStart): Draft {
  return {
    shown: start.panels.map(({ id, title, level, tab, origin, type }) => ({
      type,
      id,
      title,
      level,
      tab,
      own: origin === 'company',
    })),
    hidden: start.hidden.map(({ id, key, title, level, tab }) => ({
      id,
      title: title ?? key,
      level,
      tab,
      own: false,
    })),
    removed: [],
    reset: false,
  }
}

/** The panels of the other tabs keep their places in the whole order. */
function movedWithinTab(draft: Draft, id: number, to: number): Draft {
  const [panel] = only(draft.shown, id)
  const reordered = without(onTab(draft.shown, panel.tab), id)
  reordered.splice(to, 0, panel)
  let next = 0
  return { ...draft, shown: draft.shown.map((each) => (each.tab === panel.tab ? reordered[next++] : each)) }
}

function movedToTab(draft: Draft, id: number, tab: Tab): Draft {
  const [panel] = only(draft.shown, id)
  return { ...draft, shown: [...without(draft.shown, id), { ...panel, tab }] }
}

function changed(draft: Draft, id: number, change: Partial<DraftPanel>): Draft {
  const apply = (panels: DraftPanel[]) => panels.map((panel) => (panel.id === id ? { ...panel, ...change } : panel))
  return { ...draft, shown: apply(draft.shown), hidden: apply(draft.hidden) }
}

/** The default page: every panel in its default place, the hidden ones among them. */
function atDefaults(draft: Draft, defaults: Defaults): Draft {
  return { ...draft, shown: inDefaultPlaces([...draft.shown, ...draft.hidden], defaults), hidden: [], reset: true }
}

/** What the service holds once it has reset a page: the default places, while a hidden panel stays hidden. */
function afterServiceReset(saved: Draft, defaults: Defaults): Draft {
  return { ...saved, shown: inDefaultPlaces(saved.shown, defaults), hidden: inDefaultPlaces(saved.hidden, defaults) }
}

const inDefaultPlaces = (panels: DraftPanel[], defaults: Defaults) =>
  defaults.flatMap(({ id, level, tab }) => only(panels, id).map((panel) => ({ ...panel, level, tab })))

/** What differs from what is saved, or from the defaults once the page was reset. */
function changesBetween(saved: Draft, draft: Draft, defaults: Defaults): ArrangementChanges {
  const start = draft.reset ? afterServiceReset(saved, defaults) : saved
  const startOrder = (draft.reset ? defaults : saved.shown).map(({ id }) => id)

  const order = draft.shown.map(({ id }) => id)
  const orderChanged = differsWithinATab(start, startOrder, draft.shown)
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

/** Whether some tab reads otherwise than the service would leave it unasked: a panel new on a tab goes last. */
function differsWithinATab(start: Draft, startOrder: number[], shown: DraftPanel[]): boolean {
  const before = new Map([...start.shown, ...start.hidden].map((panel) => [panel.id, panel.tab]))
  const tabs = new Map(shown.map((panel) => [panel.id, panel.tab]))
  const kept = startOrder.filter((id) => tabs.has(id))
  const changedTab = (id: number) => tabs.get(id) !== before.get(id)
  const unasked = [...kept.filter((id) => !changedTab(id)), ...kept.filter(changedTab)]
  return [...new Set(tabs.values())].some((tab) => {
    const asked = onTab(shown, tab).map(({ id }) => id)
    return String(asked) !== String(unasked.filter((id) => tabs.get(id) === tab))
  })
}

function panelChange(start: Draft, panel: DraftPanel, hidden: boolean): PanelChange[] {
  const [wasHidden] = only(start.hidden, panel.id)
  const was = wasHidden ?? only(start.shown, panel.id)[0]
  const change: PanelChange = {
    panel_id: panel.id,
    ...(panel.level !== was.level && { level: panel.level }),
    ...(panel.title !== was.title && { title: panel.title }),
    ...(panel.tab !== was.tab && { tab: panel.tab }),
    ...(hidden !== Boolean(wasHidden) && { hidden }),
  }
  return Object.keys(change).length > 1 ? [change] : []
}
