import { useRef, type KeyboardEvent, type ReactNode } from 'react'

import type { Tab } from '../../api/panels.ts'
import type { PageTab } from './pageTabs.ts'
import { panelId, tabId } from './tabIds.ts'

type Props = {
  tabs: PageTab[]
  open: Tab | undefined
  onChoose: (tab: Tab) => void
  /** An action of its own at the end of the bar. */
  children: ReactNode
}

/** The tabs of the page in a bar that stays in view. The arrow keys move the focus, Enter or Space chooses. */
export function TabBar({ tabs, open, onChoose, children }: Props) {
  const list = useRef<HTMLDivElement>(null)

  function moveFocus(event: KeyboardEvent) {
    const buttons = [...list.current!.children] as HTMLElement[]
    const at = buttons.indexOf(event.target as HTMLElement)
    const next = {
      ArrowLeft: (at - 1 + buttons.length) % buttons.length,
      ArrowRight: (at + 1) % buttons.length,
      Home: 0,
      End: buttons.length - 1,
    }[event.key]
    if (next === undefined) return
    event.preventDefault()
    buttons[next].focus()
  }

  return (
    <div
      data-tab-bar
      className="sticky top-0 z-10 flex items-center justify-between border-y border-border bg-page max-[800px]:grid max-[800px]:grid-cols-4"
    >
      <div
        ref={list}
        role="tablist"
        aria-label="Company figures"
        tabIndex={-1}
        onKeyDown={moveFocus}
        className="flex gap-4 desktop:gap-8 max-[800px]:contents"
      >
        {tabs.map(({ key, label }) => (
          <button
            key={key}
            type="button"
            role="tab"
            id={tabId(key)}
            aria-selected={key === open}
            aria-controls={panelId(key)}
            tabIndex={key === open ? 0 : -1}
            onClick={() => onChoose(key)}
            className="px-5 text-size-note font-label text-muted hover:bg-hover hover:text-focus focus-visible:[outline-offset:calc(-1*var(--size-focus))] aria-selected:text-accent aria-selected:shadow-[inset_0_calc(-1*var(--size-focus))_var(--color-accent)] desktop:px-12 desktop:text-size-control max-[800px]:px-2 max-[800px]:text-size-caption max-[800px]:leading-title forced-colors:aria-selected:border-b-(length:--size-focus) forced-colors:aria-selected:border-[Highlight]"
          >
            {label}
          </button>
        ))}
      </div>
      {children}
    </div>
  )
}
