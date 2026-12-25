import { useEffect, useRef, useState, type MouseEvent, type PointerEvent } from 'react'

const HOLD_MS = 260
const MOST_BEFORE_HOLD = 5

type Drag = {
  id: number
  pointer: number
  row: HTMLElement
  startY: number
  /** From the row's top to the pointer. */
  grip: number
  held: boolean
  from: number
  to: number
  timer?: number
}
type Dragged = { id: number; offset: number; to: number }
type Props = { onPickUp: (id: number) => void; onDrop: (id: number, to: number) => void }

/**
 * Drags the rows of a list by their handles. A mouse picks a row up at once; a touch must be held first,
 * and scrolls the page when it moves before that. The list must be the offset parent of its rows.
 */
export function useRowDrag({ onPickUp, onDrop }: Props) {
  const list = useRef<HTMLOListElement>(null)
  const drag = useRef<Drag | null>(null)
  const [dragged, setDragged] = useState<Dragged | null>(null)

  function pickUp(started: Drag) {
    started.held = true
    setDragged({ id: started.id, offset: 0, to: started.from })
    onPickUp(started.id)
  }

  function finish() {
    clearTimeout(drag.current?.timer)
    drag.current = null
    setDragged(null)
  }

  useEffect(() => {
    const node = list.current!
    // Without this the browser scrolls with the held touch and cancels its pointer.
    const keepStill = (event: TouchEvent) => {
      if (drag.current?.held && event.cancelable) event.preventDefault()
    }
    const cancelWithEscape = (event: KeyboardEvent) => {
      if (event.key === 'Escape' && drag.current) finish()
    }
    node.addEventListener('touchmove', keepStill, { passive: false })
    window.addEventListener('keydown', cancelWithEscape)
    return () => {
      node.removeEventListener('touchmove', keepStill)
      window.removeEventListener('keydown', cancelWithEscape)
      clearTimeout(drag.current?.timer)
    }
  }, [])

  const handleProps = (id: number) => ({
    onPointerDown(event: PointerEvent<HTMLElement>) {
      if (drag.current || !event.isPrimary || event.button !== 0) return
      const row = event.currentTarget.closest('li')!
      const from = rowsOf(row).indexOf(row)
      const started: Drag = {
        id,
        pointer: event.pointerId,
        row,
        startY: event.clientY,
        grip: event.clientY - topOf(row.parentElement!) - row.offsetTop,
        held: false,
        from,
        to: from,
      }
      drag.current = started
      event.currentTarget.setPointerCapture?.(event.pointerId)
      if (event.pointerType === 'touch') started.timer = window.setTimeout(() => pickUp(started), HOLD_MS)
      else pickUp(started)
    },
    onPointerMove(event: PointerEvent) {
      const now = drag.current
      if (now?.pointer !== event.pointerId) return
      if (now.held) {
        const place = placeUnder(now, event.clientY)
        now.to = place.to
        setDragged({ id, ...place })
      } else if (Math.abs(event.clientY - now.startY) > MOST_BEFORE_HOLD) finish()
    },
    onPointerUp(event: PointerEvent) {
      const now = drag.current
      if (now?.pointer !== event.pointerId) return
      finish()
      if (now.to !== now.from) onDrop(id, now.to)
    },
    onPointerCancel(event: PointerEvent) {
      if (drag.current?.pointer === event.pointerId) finish()
    },
    onContextMenu(event: MouseEvent) {
      if (drag.current) event.preventDefault()
    },
  })

  return { list, dragged, handleProps }
}

const rowsOf = (row: HTMLElement) => [...row.parentElement!.children] as HTMLElement[]
const topOf = (element: HTMLElement) => element.getBoundingClientRect().top

/** How far the dragged row is from its own place, and the index of the row under its middle. */
function placeUnder({ row, grip }: Drag, clientY: number) {
  const top = clientY - topOf(row.parentElement!) - grip
  const middle = top + row.offsetHeight / 2
  const rows = rowsOf(row)
  const under = rows.findIndex((each) => middle < each.offsetTop + each.offsetHeight)
  return { offset: top - row.offsetTop, to: under < 0 ? rows.length - 1 : under }
}
