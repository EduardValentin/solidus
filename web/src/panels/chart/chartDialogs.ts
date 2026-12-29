import { createContext } from 'react'

/** What a panel's frame asks of a chart inside it. */
type ChartDialogs = {
  actions?: HTMLDivElement | null
  /** Draw the larger view too. */
  larger?: { onClose: () => void }
}

export const ChartDialogs = createContext<ChartDialogs>({})
