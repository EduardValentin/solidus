import { Tabs as Base } from '@base-ui/react/tabs'
import { ChevronDown } from 'lucide-react'
import { useLayoutEffect, useRef, useState, type ReactNode } from 'react'
import { Link, type To } from 'react-router'

import { Button } from './Button.tsx'
import { Menu, type MenuItem } from './Menu.tsx'

const tab =
  'inline-flex min-h-11 items-center border-b-2 border-transparent text-control font-medium text-secondary hover:text-ink aria-[current=page]:border-accent aria-[current=page]:text-ink data-active:border-accent data-active:text-ink'

type ListProps = { label: string; items: MenuItem[]; children: ReactNode; end?: ReactNode }

function ResponsiveList({ label, items, children, end }: ListProps) {
  const box = useRef<HTMLDivElement>(null)
  const list = useRef<HTMLDivElement>(null)
  const [collapsed, setCollapsed] = useState(false)
  useLayoutEffect(() => {
    const parent = box.current!
    const links = list.current!
    if (!window.ResizeObserver) return
    const observer = new ResizeObserver(() => setCollapsed(links.offsetWidth > parent.clientWidth))
    observer.observe(parent)
    observer.observe(links)
    return () => observer.disconnect()
  }, [])
  return (
    <div className="flex min-w-0 items-end gap-2 border-b border-rule">
      <div ref={box} className="relative min-w-0 flex-1">
      <div className={collapsed ? 'invisible absolute inset-x-0 overflow-hidden' : undefined} inert={collapsed}>
        <div ref={list} className="flex w-max gap-4 medium:gap-6">
          {children}
        </div>
      </div>
        {collapsed && (
          <Menu
            title={label}
            items={items}
            trigger={<Button trailing={ChevronDown}>{items.find((i) => i.selected)?.label ?? label}</Button>}
          />
        )}
      </div>
      {end}
    </div>
  )
}

type Options<T> = { label: string; value: T }

export function NavTabs<T extends string>({
  label,
  value,
  items,
  end,
}: Options<T> & {
  items: (Options<T> & { to: To })[]
  /** A control at the far end of the row, over the same rule. */
  end?: ReactNode
}) {
  return (
    <nav aria-label={label}>
      <ResponsiveList label={label} items={items.map((item) => ({ ...item, selected: item.value === value }))} end={end}>
        {items.map((item) => (
          <Link className={tab} key={item.value} to={item.to} aria-current={item.value === value ? 'page' : undefined}>
            {item.label}
          </Link>
        ))}
      </ResponsiveList>
    </nav>
  )
}

export function Tabs<T extends string>({
  label,
  value,
  items,
  onChange,
}: Options<T> & {
  items: (Options<T> & { content: ReactNode })[]
  onChange: (value: T) => void
}) {
  return (
    <Base.Root value={value} onValueChange={(next) => onChange(next as T)}>
      <ResponsiveList
        label={label}
        items={items.map((item) => ({
          label: item.label,
          onSelect: () => onChange(item.value),
          selected: item.value === value,
        }))}
      >
        <Base.List aria-label={label} className="flex gap-4 medium:gap-6">
          {items.map((item) => (
            <Base.Tab className={tab} key={item.value} value={item.value}>
              {item.label}
            </Base.Tab>
          ))}
        </Base.List>
      </ResponsiveList>
      {items.map((item) => (
        <Base.Panel keepMounted key={item.value} value={item.value} className="pt-4">
          {item.content}
        </Base.Panel>
      ))}
    </Base.Root>
  )
}
