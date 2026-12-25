import type { InputHTMLAttributes } from 'react'

export function Checkbox({ label, ...input }: InputHTMLAttributes<HTMLInputElement> & { label: string }) {
  return (
    <label className="flex min-h-target items-center gap-9">
      <input
        type="checkbox"
        className="m-0 grid size-20 min-h-0 min-w-0 flex-none appearance-none place-items-center rounded-[var(--space-4)] border-2 border-edge checked:after:font-title checked:after:leading-none checked:after:content-['✓'] forced-colors:appearance-auto"
        {...input}
      />
      {label}
    </label>
  )
}
