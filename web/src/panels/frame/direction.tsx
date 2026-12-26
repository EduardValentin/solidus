import type { ReactNode } from 'react'

import type { PanelData } from '../../api/panels.ts'
import { changeTone, shortFigure } from '../../ui/format.ts'
import { Change } from '../../ui/Stat.tsx'

type Direction = ReturnType<typeof changeTone>

/** Which way a headline's figure moved: two figures that are written alike moved neither way. */
export function headlineDirection({ value, previous, change_pct, unit }: NonNullable<PanelData['headline']>): Direction {
  if (value === null) return 'neutral'
  if (change_pct !== null) return changeTone(change_pct)
  if (previous === null || shortFigure(previous, unit ?? '') === shortFigure(value, unit ?? '')) return 'neutral'
  return value > previous ? 'gain' : value < previous ? 'loss' : 'neutral'
}

export function DirectedChange({ direction, children }: { direction: Direction; children: ReactNode }) {
  return (
    <span data-direction={direction}>
      <Change tone={direction}>{children}</Change>
    </span>
  )
}
