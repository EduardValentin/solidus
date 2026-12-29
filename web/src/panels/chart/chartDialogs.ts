import { createContext } from 'react'

/** What a panel's frame asks of a chart inside it. */
type ChartDialogs = {
  /** Draw the larger view too. */
  larger?: { onClose: () => void }
}

export const ChartDialogs = createContext<ChartDialogs>({})
