import { useEffect, useRef } from 'react'

export function PageHeading({ title, subtitle }: { title: string; subtitle?: string }) {
  const heading = useRef<HTMLHeadingElement>(null)

  useEffect(() => {
    document.title = `${title} · Solidus`
    heading.current?.focus()
  }, [title])

  return (
    <div className="mt-32 mb-26 max-tablet:my-20">
      <h1 ref={heading} tabIndex={-1} className="m-0 focus:outline-none">
        {title}
      </h1>
      {subtitle && <p className="mt-4 mb-0 text-size-note text-muted">{subtitle}</p>}
    </div>
  )
}
