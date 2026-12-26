import { Popover } from '@base-ui/react/popover'
import { cx } from 'class-variance-authority'
import { Check, type LucideIcon } from 'lucide-react'
import { createContext, useContext, useId, useState, type ReactElement, type ReactNode } from 'react'
import { Link, type To } from 'react-router'

import { Button } from './Button.tsx'
import { Dialog } from './Dialog.tsx'
import { moveFocus } from './moveFocus.ts'
import { useIsPhone } from './useIsPhone.ts'

export type MenuItem = {
  label: string
  icon?: LucideIcon
  selected?: boolean
  end?: ReactNode
  divider?: boolean
} & ({ to: To } | { onSelect: () => void; unavailable?: boolean | string; disabled?: boolean; destructive?: boolean })

type Props = {
  title: string
  trigger: ReactElement
  items: MenuItem[]
  header?: (close: () => void) => ReactNode
  footer?: ReactNode
}

const itemStyle =
  'flex min-h-12 w-full items-center gap-3 rounded-control px-3 py-2 text-left hover:bg-hover medium:min-h-11 medium:text-control'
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
    return (
      <Button variant="plain" {...props}>
        {label}
      </Button>
    )
  return (
    <button type="button" onKeyDown={moveFocus} className={itemStyle} {...props}>
      <Icon aria-hidden size={18} />
      {label}
    </button>
  )
}

export function Menu({ title, trigger, items, header, footer }: Props) {
  const id = useId()
  const sheet = useIsPhone()
  const [open, setOpen] = useState(false)
  const close = () => setOpen(false)
  const rows = (
    <>
      {header?.(close)}
      <ul>
        {items.map(({ label, icon: Icon, selected, end, divider, ...item }, index) => {
          const blocked = 'onSelect' in item && item.unavailable
          const reason = typeof blocked === 'string' && blocked
          const description = id + '-reason-' + index
          const content = (
            <>
              {Icon && <Icon aria-hidden size={18} />}
              <span className="flex-1">
                {label}
                {reason && (
                  <span className="block text-caption text-secondary" id={description}>
                    {reason}
                  </span>
                )}
              </span>
              {end}
              {selected && <Check aria-hidden size={16} />}
            </>
          )
          const row = cx(
            itemStyle,
            selected && 'bg-tint text-accent',
            blocked && 'cursor-default text-quiet',
            'destructive' in item && item.destructive && 'text-loss',
          )
          return (
            <li key={label} className={divider ? 'mt-2 border-t border-rule pt-2' : undefined}>
              {'to' in item ? (
                <Link
                  onKeyDown={moveFocus}
                  className={row}
                  to={item.to}
                  aria-current={selected ? 'page' : undefined}
                  onClick={close}
                >
                  {content}
                </Link>
              ) : (
                <button
                  onKeyDown={moveFocus}
                  className={row}
                  type="button"
                  disabled={item.disabled}
                  aria-disabled={!!blocked || undefined}
                  aria-label={reason ? label : undefined}
                  aria-describedby={reason ? description : undefined}
                  aria-pressed={selected}
                  onClick={() => {
                    if (blocked) return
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
