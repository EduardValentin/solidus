import { createContext } from 'react'

/** What a panel's frame asks of a chart inside it. */
type ChartDialogs = {
  /** Draw the larger view too. */
  larger?: { onClose: () => void }
  /** The exact values are asked for from the panel's menu, or are showing because the menu asked. */
  inspection?: 'menu' | { onClose: () => void }
}

export const ChartDialogs = createContext<ChartDialogs>({})
