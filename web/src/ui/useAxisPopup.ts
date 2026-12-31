import { useLayoutEffect, useRef } from 'react'

/** Keep the pointer on the guide even when the popup reaches either edge. */
export function useAxisPopup() {
  const popup = useRef<HTMLDivElement>(null)
  useLayoutEffect(() => {
    const node = popup.current
    const plot = node?.parentElement
    const guide = plot?.querySelector('[data-inspected]')
    if (!node || !plot || !guide) return
    const position = () => {
      const area = plot.getBoundingClientRect()
      const line = guide.getBoundingClientRect()
      const x = line.left + line.width / 2 - area.left
      const width = node.offsetWidth
      const left = Math.max(0, Math.min(x - width / 2, area.width - width))
      node.style.left = left + 'px'
      node.style.bottom = area.bottom - line.bottom + 'px'
      node.style.setProperty('--pointer', x - left + 'px')
    }
    position()
    if (!window.ResizeObserver) return
    const observer = new ResizeObserver(position)
    observer.observe(node)
    observer.observe(plot)
    observer.observe(guide)
    return () => observer.disconnect()
  })
  return popup
}
