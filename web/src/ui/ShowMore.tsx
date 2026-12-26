import { useLayoutEffect, useRef, type RefObject } from 'react'

import { Button } from './Button.tsx'

type Props = {
  more: boolean
  pending: boolean
  target: RefObject<HTMLElement | null>
  onMore: () => void
  children: string
}

export function ShowMore({ more, pending, target, onMore, children }: Props) {
  const requested = useRef(false)
  useLayoutEffect(() => {
    if (!more && requested.current && document.activeElement === document.body) target.current?.focus()
    if (!pending) requested.current = false
  }, [more, pending, target])
  if (!more) return null
  return (
    <Button
      pending={pending}
      onClick={() => {
        requested.current = true
        onMore()
      }}
    >
      {children}
    </Button>
  )
}
