import type { InputHTMLAttributes } from 'react'

import { VisuallyHidden } from './VisuallyHidden.tsx'

type Props = InputHTMLAttributes<HTMLInputElement> & { label: string; hideLabel?: boolean }

export function TextField({ label, hideLabel = false, ...input }: Props) {
  return (
    <label className="flex min-h-target max-w-full flex-wrap items-center gap-9">
      {hideLabel ? <VisuallyHidden>{label}</VisuallyHidden> : label}
      <input {...input} />
    </label>
  )
}
