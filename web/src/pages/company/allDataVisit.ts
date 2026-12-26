import { createContext } from 'react'

/** The panels drawn at All data for this visit only, and how one goes back to its own level. */
export const AllDataVisit = createContext<{ panels: ReadonlySet<number>; end: (panelId: number) => void }>({
  panels: new Set(),
  end: () => {},
})
