import { useEffect, useRef } from 'react'
import { useLocation } from 'react-router'

import { keepInView } from '../company/keepInView.ts'

/** Opens the page at the section or judgment the address names, once what the page holds has arrived. */
export function useAddressedPart(ready: boolean) {
  const { hash, search, key } = useLocation()
  const seenSearch = useRef(search)

  useEffect(() => {
    // A change of the query alone, such as the run now shown, leaves the reader where they are.
    const onlyQuery = seenSearch.current !== search
    seenSearch.current = search
    if (!ready || !hash || onlyQuery) return
    return keepInView(() => document.getElementById(hash.slice(1)), show)
  }, [ready, hash, search, key])
}

function show(part: HTMLElement) {
  if (part instanceof HTMLDetailsElement) part.open = true
  part.scrollIntoView()
  const focused = part instanceof HTMLDetailsElement ? part.querySelector('summary')! : part
  focused.focus({ preventScroll: true })
}
