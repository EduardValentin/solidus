import { ChevronDown, type LucideIcon } from 'lucide-react'
import type { ReactNode } from 'react'
import { Link, type To } from 'react-router'

import { moveFocus } from './moveFocus.ts'

type Item = { key: string; label: ReactNode; to: To; icon?: LucideIcon; divider?: boolean }

type Props = {
  label: string
  items: Item[]
  current: string | undefined
  onChoose?: () => void
  tiles?: boolean
  horizontal?: boolean | 'compact'
  location?: 'location' | 'page'
}

export function NavList({ label, items, current, onChoose, tiles, horizontal = false, location = 'location' }: Props) {
  const page = location === 'page'
  const layout = tiles ? 'grid grid-cols-2 gap-1' : horizontal === 'compact' ? 'flex flex-wrap gap-1' : horizontal ? 'flex flex-wrap gap-x-5 border-b border-rule large:gap-x-7' : page ? 'grid gap-1' : 'border-l border-rule'
  return (
    <nav aria-label={label}>
      <ul className={layout}>
        {items.map(({ key, label, to, icon: Icon, divider }) => (
          <li key={key} className={divider && !horizontal && !tiles ? 'mt-2 border-t border-rule pt-3' : undefined}>
            <Link
              to={to}
              onClick={onChoose}
              onKeyDown={moveFocus}
              aria-current={key === current ? location : undefined}
              className={
                tiles
                  ? 'hit flex h-full items-center gap-2 rounded-control px-2 py-2 text-control font-medium text-secondary hover:bg-hover aria-[current=page]:bg-tint aria-[current=page]:text-accent [&>svg]:shrink-0'
                  : horizontal === 'compact'
                  ? 'hit inline-flex items-center rounded-control px-3 text-control font-strong text-secondary hover:bg-hover aria-[current=page]:bg-tint aria-[current=page]:text-accent'
                  : horizontal
                  ? 'inline-flex min-h-11 items-center whitespace-nowrap border-b-2 border-transparent text-control font-strong text-secondary hover:text-ink focus-visible:-outline-offset-2 aria-[current=page]:border-accent aria-[current=page]:text-ink'
                  : page
                  ? 'flex min-h-12 items-center gap-3 rounded-control px-3 py-2 font-medium text-secondary hover:bg-hover focus-visible:-outline-offset-2 aria-[current=page]:bg-tint aria-[current=page]:text-accent wide:field-height wide:text-control'
                  : '-ml-px flex hit-height items-center border-l-2 border-transparent px-3 py-2 text-control text-secondary hover:bg-hover hover:text-ink focus-visible:-outline-offset-2 aria-[current=location]:border-accent aria-[current=location]:bg-tint aria-[current=location]:text-accent'
              }
            >
              {!horizontal && Icon && <Icon aria-hidden size={18} />}
              {label}
            </Link>
          </li>
        ))}
      </ul>
    </nav>
  )
}

export function NavTrigger({ current, open, onOpen }: { current: string; open: boolean; onOpen: () => void }) {
  return (
    <button
      type="button"
      className="hit flex items-center gap-2 rounded-control text-heading font-semibold hover:bg-hover max-small:gap-1 max-small:text-control"
      aria-expanded={open}
      aria-haspopup="dialog"
      onClick={onOpen}
    >
      {current}
      <ChevronDown size={18} aria-hidden />
    </button>
  )
}
