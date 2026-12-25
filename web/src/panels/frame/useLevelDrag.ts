import { useRef, type PointerEvent } from 'react'

import type { Level } from '../../api/panels.ts'
import { LEVELS, levelIndex } from './levels.ts'

const SHORTEST_DRAG = 40
const MOST_SLOPE = 1.5

/** Handlers for a panel's body: a sideways drag that starts on a `data-chart` element moves one level. */
export function useLevelDrag(level: Level, choose: (level: Level) => void) {
  const start = useRef<{ pointer: number; x: number; y: number } | null>(null)

  return {
    onPointerDown(event: PointerEvent) {
      const chart = (event.target as Element).closest('[data-chart]')
      if (!chart || !event.isPrimary || event.button !== 0) return
      chart.setPointerCapture?.(event.pointerId)
      start.current = { pointer: event.pointerId, x: event.clientX, y: event.clientY }
    },
    onPointerUp(event: PointerEvent) {
      const from = start.current
      if (from?.pointer !== event.pointerId) return
      start.current = null
      const across = event.clientX - from.x
      const down = Math.abs(event.clientY - from.y)
      if (Math.abs(across) <= SHORTEST_DRAG || Math.abs(across) <= MOST_SLOPE * down) return
      const next = LEVELS[levelIndex(level) + Math.sign(across)]
      if (next) choose(next.level)
    },
    onPointerCancel() {
      start.current = null
    },
  }
}
