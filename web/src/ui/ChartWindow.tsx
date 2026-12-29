import { useEffect, useRef, type ReactNode } from 'react'

export const chartKeys = 'Page Up and Page Down pan. Plus and minus zoom. F fits all history. Zero resets the view.'

export type WindowBounds = { start: number; size: number }
export type Navigation = WindowBounds & {
  count: number
  min: number
  reset: () => void
  change: (bounds: WindowBounds) => void
}

function move(view: Navigation, start: number, size = view.size) {
  const next = Math.max(0, Math.min(view.count - size, Math.round(start)))
  if (next !== view.start || size !== view.size) view.change({ start: next, size })
}

function zoom(view: Navigation, factor: number, anchor = 1) {
  const size = Math.min(view.count, Math.max(view.min, Math.round(view.size * factor)))
  move(view, view.start + (view.size - size) * anchor, size)
}

export function ChartWindow({ view, children }: { view: Navigation; children: ReactNode }) {
  const surface = useRef<HTMLDivElement>(null)
  const drag = useRef<{ x: number; start: number } | null>(null)
  const wheel = useRef(0)
  const pinch = useRef(0)
  const distance = useRef(0)

  useEffect(() => {
    const node = surface.current!
    function navigate(event: WheelEvent) {
      const box = node.getBoundingClientRect()
      if (event.ctrlKey || event.metaKey) {
        event.preventDefault()
        pinch.current += event.deltaY
        const factor = Math.exp(pinch.current * 0.015)
        if (Math.round(view.size * factor) !== view.size) {
          zoom(view, factor, (event.clientX - box.left) / box.width)
          pinch.current = 0
        }
      } else if (view.size < view.count && (event.shiftKey || Math.abs(event.deltaX) > Math.abs(event.deltaY))) {
        event.preventDefault()
        wheel.current += ((event.deltaX || event.deltaY) * view.size) / box.width
        const steps = Math.trunc(wheel.current)
        wheel.current -= steps
        move(view, view.start + steps)
      }
    }
    function key(event: KeyboardEvent) {
      if (event.ctrlKey || event.metaKey || event.altKey || event.defaultPrevented) return
      switch (event.key) {
        case 'PageUp':
          move(view, view.start - 1)
          break
        case 'PageDown':
          move(view, view.start + 1)
          break
        case '=':
        case '+':
          zoom(view, 0.5)
          break
        case '-':
          zoom(view, 2)
          break
        case 'f':
          move(view, 0, view.count)
          break
        case '0':
          view.reset()
          break
        default:
          return
      }
      event.preventDefault()
    }
    function touch(event: TouchEvent) {
      if (event.touches.length !== 2) {
        distance.current = 0
        return
      }
      drag.current = null
      const [a, b] = Array.from(event.touches)
      const span = Math.hypot(a.clientX - b.clientX, a.clientY - b.clientY)
      if (!distance.current || event.type === 'touchstart') {
        distance.current = span
        return
      }
      if (!span) return
      event.preventDefault()
      const factor = distance.current / span
      if (Math.round(view.size * factor) === view.size) return
      const box = node.getBoundingClientRect()
      zoom(view, factor, ((a.clientX + b.clientX) / 2 - box.left) / box.width)
      distance.current = span
    }
    node.addEventListener('wheel', navigate, { passive: false })
    node.addEventListener('keydown', key)
    node.addEventListener('dblclick', view.reset)
    node.addEventListener('touchstart', touch)
    node.addEventListener('touchmove', touch, { passive: false })
    return () => {
      node.removeEventListener('wheel', navigate)
      node.removeEventListener('keydown', key)
      node.removeEventListener('dblclick', view.reset)
      node.removeEventListener('touchstart', touch)
      node.removeEventListener('touchmove', touch)
    }
  }, [view])

  return (
    <div
      ref={surface}
      className="h-full min-w-0 touch-pan-y select-none"
      onPointerDown={(event) => {
        if (event.button !== 0 || !event.isPrimary) return
        drag.current = { x: event.clientX, start: view.start }
        const plot = event.currentTarget.querySelector('[role="slider"]') ?? event.currentTarget
        plot.setPointerCapture?.(event.pointerId)
      }}
      onPointerMove={(event) => {
        if (!drag.current || !event.isPrimary) return
        const dx = drag.current.x - event.clientX
        if (Math.abs(dx) > 6) move(view, drag.current.start + (dx * view.size) / event.currentTarget.clientWidth)
      }}
      onPointerUp={() => (drag.current = null)}
      onLostPointerCapture={() => (drag.current = null)}
      onPointerCancel={() => (drag.current = null)}
    >
      {children}
    </div>
  )
}
