import { useLayoutEffect, useRef, useState } from 'react'
import { useLocation, useNavigate } from 'react-router'

import type { Tab } from '../../api/panels.ts'
import { tabNamed, type PageTab } from './pageTabs.ts'

/**
 * The tab the address names, the tabs opened so far, and how to choose one, which adds one history entry.
 * `barStart` marks where the bar of tabs stands: a chosen tab begins there when the page was scrolled past it.
 */
export function useOpenTab(tabs: PageTab[]) {
  const { search, hash } = useLocation()
  const navigate = useNavigate()
  const open = tabNamed(tabs, hash)?.key
  const [opened, setOpened] = useState<Tab[]>([])
  const barStart = useRef<HTMLDivElement>(null)
  const chosen = useRef<Tab>(undefined)

  if (open && !opened.includes(open)) setOpened([...opened, open])

  useLayoutEffect(() => {
    if (!open || chosen.current !== open) return
    chosen.current = undefined
    const above = barStart.current?.getBoundingClientRect().top ?? 0
    if (above < 0) window.scrollBy(0, above)
  }, [open])

  function choose(tab: Tab, nextSearch = search) {
    if (tab === open && nextSearch === search) return
    if (tab !== open) chosen.current = tab
    navigate({ search: nextSearch, hash: tab }, { replace: tab === open })
  }

  return { open, opened, choose, barStart }
}
