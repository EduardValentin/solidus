import { createContext, useContext } from 'react'
import { usePlotArea } from 'recharts'

/** The place among the shown periods of the one whose exact values show. */
export const InspectedPeriod = createContext<number | null>(null)

/** Marks where the chart draws its periods, for `Inspect` to find one by, and the period it shows. */
export function PeriodGuide({ slots }: { slots: (number | null)[] }) {
  const inspected = useContext(InspectedPeriod)
  const area = usePlotArea()
  if (!area) return null
  const { x, y, width, height } = area
  const middle = x + (slots.indexOf(inspected ?? 0) + 0.5) * (width / slots.length)
  return (
    <>
      <rect data-plot-area x={x} y={y} width={width} height={height} fill="none" />
      {inspected !== null && (
        <line data-inspected x1={middle} x2={middle} y1={y} y2={y + height} className="stroke-edge" strokeWidth={2} />
      )}
    </>
  )
}
