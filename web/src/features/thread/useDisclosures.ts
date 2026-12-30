import { useState } from 'react'

function changed(ids: ReadonlySet<number>, id: number, present: boolean) {
  const next = new Set(ids)
  if (present) next.add(id)
  else next.delete(id)
  return next
}

/**
 * Which groups are open. Under a filter every match is open until the owner closes it, and what was open before
 * comes back when the filter is cleared.
 */
export function useDisclosures(search: string, initial?: number) {
  const [opened, setOpened] = useState<ReadonlySet<number>>(new Set())
  const [initialized, setInitialized] = useState(false)
  if (initial !== undefined && !initialized) {
    setInitialized(true)
    setOpened(new Set([initial]))
  }
  const [filtered, setFiltered] = useState({ search: '', closed: new Set<number>() as ReadonlySet<number> })
  const closed = filtered.search === search ? filtered.closed : new Set<number>()

  return {
    isOpen: (id: number) => (search ? !closed.has(id) : opened.has(id)),
    setOpen(id: number, open: boolean) {
      if (search) setFiltered({ search, closed: changed(closed, id, !open) })
      else setOpened((ids) => changed(ids, id, open))
    },
    /** Opens a group as the history stands without a filter. */
    open: (id: number) => setOpened((ids) => changed(ids, id, true)),
  }
}
