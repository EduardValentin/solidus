import { useEffect, useRef } from 'react'

export function PageHeading({ title }: { title: string }) {
  const heading = useRef<HTMLHeadingElement>(null)

  useEffect(() => {
    document.title = `${title} · Solidus`
    heading.current?.focus()
  }, [title])

  return (
    <h1 ref={heading} tabIndex={-1} className="mt-32 mb-26 focus:outline-none max-tablet:my-20">
      {title}
    </h1>
  )
}
