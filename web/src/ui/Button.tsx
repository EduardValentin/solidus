import type { ButtonHTMLAttributes } from 'react'

import { outlineStyle } from './outlineStyle.ts'

const VARIANTS = {
  plain: 'rounded-control',
  outline: outlineStyle,
  row: 'rounded-(--space-8) border border-edge bg-handle disabled:border-border disabled:bg-transparent',
}

type Props = ButtonHTMLAttributes<HTMLButtonElement> & { variant?: keyof typeof VARIANTS }

export function Button({ variant = 'outline', className = '', type = 'button', ...rest }: Props) {
  return (
    <button
      type={type}
      className={`inline-flex items-center justify-center gap-9 font-label enabled:hover:bg-hover enabled:hover:text-focus disabled:cursor-default disabled:text-muted ${VARIANTS[variant]} ${className}`}
      {...rest}
    />
  )
}
