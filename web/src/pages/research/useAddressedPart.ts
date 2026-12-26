import { useEffect, useRef } from 'react'
import { useLocation, useNavigationType } from 'react-router'

import { keepInView } from '../../features/company/keepInView.ts'

/** Opens the page at the section or judgment the address names, once what the page holds has arrived. */
export function useAddressedPart(ready: boolean) {
  const { hash, search, key } = useLocation()
  const how = useNavigationType()
  const seenSearch = useRef(search)
  const seenHash = useRef(hash)

  useEffect(() => {
    // A change of the query alone, such as the run now shown, leaves the reader where they are.
    const onlyQuery = seenSearch.current !== search
    seenSearch.current = search
    const left = seenHash.current
    seenHash.current = hash
    if (!ready || onlyQuery) return
    if (hash) return keepInView(() => document.getElementById(hash.slice(1)), show)
    // Back to an address that names no part takes away the report that held the focus.
    if (how === 'POP' && left) document.querySelector<HTMLElement>('[data-report]')?.focus()
  }, [ready, hash, search, key, how])
}

function show(part: HTMLElement) {
  if (part instanceof HTMLDetailsElement) part.open = true
  part.scrollIntoView()
  const focused = part instanceof HTMLDetailsElement ? part.querySelector('summary')! : part
  focused.focus({ preventScroll: true })
}
