import { useLayoutEffect, useRef, useState } from 'react'
import { useLocation, useNavigate } from 'react-router'

import type { Tab } from '../../api/panels.ts'
import { tabNamed, type PageTab } from '../../features/company/pageTabs.ts'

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
  const previous = useRef(open)

  if (open && !opened.includes(open)) setOpened([...opened, open])

  useLayoutEffect(() => {
    const last = previous.current
    previous.current = open
    if (!last || !open || last === open) return
    const above = barStart.current?.getBoundingClientRect().top ?? 0
    const inset = parseFloat(document.documentElement.style.scrollPaddingTop) || 0
    if (above < inset) window.scrollBy(0, above - inset)
  }, [open])

  function choose(tab: Tab, nextSearch = search, panelId?: number) {
    if (!panelId && tab === open && nextSearch === search) return
    navigate({ search: nextSearch, hash: panelId ? `panel-${panelId}` : tab }, { replace: tab === open })
  }

  return { open, opened, choose, barStart }
}
