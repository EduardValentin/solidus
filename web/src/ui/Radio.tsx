import type { InputHTMLAttributes } from 'react'

export function Radio({ label, ...input }: InputHTMLAttributes<HTMLInputElement> & { label: string }) {
  return (
    <label className="flex min-h-target items-center gap-9">
      <input
        type="radio"
        className="m-0 grid size-20 min-h-0 min-w-0 flex-none appearance-none place-items-center rounded-full border-2 border-edge p-0 checked:after:size-8 checked:after:rounded-full checked:after:bg-accent forced-colors:appearance-auto"
        {...input}
      />
      {label}
    </label>
  )
}
