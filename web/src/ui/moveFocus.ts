import type { KeyboardEvent } from 'react'

export function moveFocus(event: KeyboardEvent<HTMLButtonElement | HTMLAnchorElement>) {
  const { currentTarget, key } = event
  const rows = [...currentTarget.closest('ul')!.querySelectorAll<HTMLElement>('a, button:enabled')]
  const index = rows.indexOf(currentTarget)
  const next = new Map([
    ['ArrowDown', (index + 1) % rows.length],
    ['ArrowRight', (index + 1) % rows.length],
    ['ArrowUp', (index + rows.length - 1) % rows.length],
    ['ArrowLeft', (index + rows.length - 1) % rows.length],
    ['Home', 0],
    ['End', rows.length - 1],
  ]).get(key)
  if (next !== undefined) {
    event.preventDefault()
    rows[next]?.focus()
  }
}
