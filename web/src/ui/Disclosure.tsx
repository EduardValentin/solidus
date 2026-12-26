import { cx } from 'class-variance-authority'
import { ChevronDown } from 'lucide-react'
import type { ComponentProps, ReactNode } from 'react'

type Props = Omit<ComponentProps<'details'>, 'title'> & { title: ReactNode; meta?: ReactNode; action?: ReactNode }

export function Disclosure({ title, meta, action, children, ...rest }: Props) {
  const label = (
    <>
      <span className="min-w-0 flex-1 font-medium">{title}</span>
      {meta && <span className="text-caption text-quiet">{meta}</span>}
    </>
  )
  const row = 'flex min-h-11 items-center gap-2 py-2 text-control'
  if (children == null || children === false) {
    return (
      <div id={rest.id} tabIndex={rest.tabIndex} className={cx(row, rest.className)}>
        {label}
        {action ?? <span aria-hidden className="w-4.5 shrink-0" />}
      </div>
    )
  }
  return (
    // eslint-disable-next-line jsx-a11y-x/no-noninteractive-element-interactions -- Escape also works from the expanded content
    <details
      {...rest}
      className={cx('group/disclosure', rest.className)}
      onKeyDown={(event) => {
        rest.onKeyDown?.(event)
        if (event.key !== 'Escape' || event.defaultPrevented || !event.currentTarget.open) return
        event.preventDefault()
        event.stopPropagation()
        event.currentTarget.open = false
        event.currentTarget.querySelector('summary')?.focus()
      }}
    >
      <summary className={row}>
        {label}
        <ChevronDown size={18} aria-hidden className="text-secondary group-open/disclosure:rotate-180" />
      </summary>
      <div className="border-t border-rule py-3 text-control text-secondary">{children}</div>
    </details>
  )
}
