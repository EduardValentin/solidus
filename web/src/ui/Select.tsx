import type { SelectHTMLAttributes } from 'react'

type Props = SelectHTMLAttributes<HTMLSelectElement> & { label: string }

export function Select({ label, children, ...select }: Props) {
  return (
    <label className="flex min-h-target items-center gap-9">
      {label}
      <span className="relative flex">
        <select className="appearance-none pr-40 forced-colors:appearance-auto" {...select}>
          {children}
        </select>
        <span
          aria-hidden="true"
          className="pointer-events-none absolute top-1/2 right-16 size-8 -translate-y-1/2 rotate-45 border-r-2 border-b-2 forced-colors:hidden"
        />
      </span>
    </label>
  )
}
