import { Popover } from '@base-ui/react/popover'
import { cx } from 'class-variance-authority'
import { Check, type LucideIcon } from 'lucide-react'
import { createContext, useContext, useState, type KeyboardEvent, type ReactElement, type ReactNode } from 'react'
import { Link, type To } from 'react-router'

import { Button } from './Button.tsx'
import { Dialog } from './Dialog.tsx'
import { useMediaQuery } from './useMediaQuery.ts'

export type MenuItem = {
  label: string
  icon?: LucideIcon
  selected?: boolean
  end?: ReactNode
  divider?: boolean
} & ({ to: To } | { onSelect: () => void; disabled?: boolean; destructive?: boolean })

type Props = {
  title: string
  trigger: ReactElement
  items: MenuItem[]
  header?: (close: () => void) => ReactNode
  footer?: ReactNode
}

function move(event: KeyboardEvent<HTMLButtonElement | HTMLAnchorElement>) {
  const rows = [...event.currentTarget.closest('ul')!.querySelectorAll<HTMLElement>('a, button:enabled')]
  const index = rows.indexOf(document.activeElement as HTMLElement)
  const next = new Map([
    ['ArrowDown', (index + 1) % rows.length],
    ['ArrowUp', (index + rows.length - 1) % rows.length],
    ['Home', 0],
    ['End', rows.length - 1],
  ]).get(event.key)
  if (next !== undefined) {
    event.preventDefault()
    rows[next]?.focus()
  }
}

const itemStyle = 'flex min-h-12 w-full items-center gap-3 rounded-control px-3 py-2 text-left hover:bg-hover medium:min-h-11 medium:text-control'
const InsideMenu = createContext(false)

type ActionProps = {
  icon: LucideIcon
  label: string
  unavailable?: boolean
  describedBy?: string
  onClick: () => void
}

export function MenuAction({ icon: Icon, label, unavailable, describedBy, onClick }: ActionProps) {
  const props = { 'aria-disabled': unavailable, 'aria-describedby': describedBy, onClick }
  if (!useContext(InsideMenu))
    return <Button variant="plain" {...props}>{label}</Button>
  return (
    <button type="button" onKeyDown={move} className={itemStyle} {...props}>
      <Icon aria-hidden size={18} />
      {label}
    </button>
  )
}

export function Menu({ title, trigger, items, header, footer }: Props) {
  const sheet = useMediaQuery('(max-width: 760px)')
  const [open, setOpen] = useState(false)
  const close = () => setOpen(false)
  const rows = (
    <>
      {header?.(close)}
      <ul>
        {items.map(({ label, icon: Icon, selected, end, divider, ...item }) => {
          const content = (
            <>
              {Icon && <Icon aria-hidden size={18} />}
              <span className="flex-1">{label}</span>
              {end}
              {selected && <Check aria-hidden size={16} />}
            </>
          )
          const row = cx(
            itemStyle,
            selected && 'bg-tint text-accent',
            'destructive' in item && item.destructive && 'text-loss',
          )
          return (
            <li key={label} className={divider ? 'mt-2 border-t border-rule pt-2' : undefined}>
              {'to' in item ? (
                <Link
                  onKeyDown={move}
                  className={row}
                  to={item.to}
                  aria-current={selected ? 'page' : undefined}
                  onClick={close}
                >
                  {content}
                </Link>
              ) : (
                <button
                  onKeyDown={move}
                  className={row}
                  type="button"
                  disabled={item.disabled}
                  aria-pressed={selected}
                  onClick={() => {
                    close()
                    item.onSelect()
                  }}
                >
                  {content}
                </button>
              )}
            </li>
          )
        })}
        {footer && (
          <li>
            <InsideMenu value>{footer}</InsideMenu>
          </li>
        )}
      </ul>
    </>
  )
  if (sheet)
    return (
      <Dialog trigger={trigger} open={open} title={title} onOpen={() => setOpen(true)} onClose={close}>
        {rows}
      </Dialog>
    )
  return (
    <Popover.Root open={open} onOpenChange={setOpen}>
      <Popover.Trigger render={trigger} />
      <Popover.Portal>
        <Popover.Positioner align="end" sideOffset={6} className="z-50">
          <Popover.Popup
            aria-label={title}
            className="max-h-(--available-height) w-72 max-w-(--available-width) overflow-auto rounded-panel border border-rule bg-raised p-2 text-ink shadow-floating"
          >
            {rows}
          </Popover.Popup>
        </Popover.Positioner>
      </Popover.Portal>
    </Popover.Root>
  )
}
