import { useEffect, useRef, type ReactNode } from 'react'
import { useLocation } from 'react-router'

type Props = {
  title: string
  subtitle?: string
  /** What stands beside the title instead of under it; such a heading is closer to what follows. */
  beside?: ReactNode
  action?: ReactNode
}

export function PageHeading({ title, subtitle, beside, action }: Props) {
  const { pathname } = useLocation()
  const heading = useRef<HTMLHeadingElement>(null)

  useEffect(() => {
    document.title = `${title} · Solidus`
  }, [title])

  // Once per page: a title that changes later must not take the focus or the scroll position back.
  useEffect(() => heading.current?.focus(), [pathname])

  const margins = beside ? 'my-16 gap-x-16 max-tablet:my-6' : 'mt-32 mb-26 gap-9 max-tablet:my-20'

  return (
    <div className={`flex flex-wrap items-center justify-between ${margins}`}>
      <div className={beside ? 'flex min-w-0 flex-wrap items-center gap-x-12' : 'min-w-0'}>
        <h1 ref={heading} tabIndex={-1} className="m-0 focus:outline-none">
          {title}
        </h1>
        {subtitle && <p className="mt-4 mb-0 text-size-note text-muted">{subtitle}</p>}
        {beside}
      </div>
      {action}
    </div>
  )
}
