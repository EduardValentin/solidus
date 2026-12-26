import { useCallback, useEffect } from 'react'

const left = new Map<string, { href: string; y: number }>()

/**
 * Comes back to a list where it was left: the link that was followed takes the focus at its old scroll position.
 * Call it in the component that renders the page, so that it runs after the page has focused its heading.
 */
export function useReturnFocus(list: string, ready: boolean) {
  useEffect(() => {
    const held = left.get(list)
    if (!ready || !held) return
    left.delete(list)
    const link = document.querySelector<HTMLElement>(`main a[href$="${held.href}"]`)
    if (!link) return
    window.scrollTo(0, held.y)
    link.focus({ preventScroll: true })
  }, [list, ready])

  return useCallback((href: string) => void left.set(list, { href, y: window.scrollY }), [list])
}
