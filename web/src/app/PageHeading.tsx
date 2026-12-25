import { useEffect, useRef, type ReactNode } from 'react'
import { useLocation } from 'react-router'

type Props = { title: string; subtitle?: string; action?: ReactNode }

export function PageHeading({ title, subtitle, action }: Props) {
  const { pathname } = useLocation()
  const heading = useRef<HTMLHeadingElement>(null)

  useEffect(() => {
    document.title = `${title} · Solidus`
  }, [title])

  // Once per page: a title that changes later must not take the focus or the scroll position back.
  useEffect(() => heading.current?.focus(), [pathname])

  return (
    <div className="mt-32 mb-26 flex flex-wrap items-center justify-between gap-9 max-tablet:my-20">
      <div className="min-w-0">
        <h1 ref={heading} tabIndex={-1} className="m-0 focus:outline-none">
          {title}
        </h1>
        {subtitle && <p className="mt-4 mb-0 text-size-note text-muted">{subtitle}</p>}
      </div>
      {action}
    </div>
  )
}
