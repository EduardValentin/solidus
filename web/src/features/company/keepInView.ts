const OWNER_INPUTS = ['wheel', 'touchstart', 'pointerdown', 'keydown']

/**
 * Places what `find` returns, and places it again while the data around it arrives and moves it, until the
 * owner acts. Returns how to stop.
 */
export function keepInView(find: () => HTMLElement | null, place: (element: HTMLElement) => void) {
  const show = () => {
    const element = find()
    if (element) place(element)
  }
  const growth = new ResizeObserver(show)
  const changes = new MutationObserver(show)
  const acted = new AbortController()
  const stop = () => {
    growth.disconnect()
    changes.disconnect()
    acted.abort()
  }
  show()
  growth.observe(document.body)
  changes.observe(document.body, { childList: true, subtree: true, attributeFilter: ['hidden'] })
  // In the capture phase, so that the key press that chose the place, still on its way up, does not count.
  OWNER_INPUTS.forEach((input) =>
    window.addEventListener(input, stop, { signal: acted.signal, passive: true, capture: true }),
  )
  return stop
}
