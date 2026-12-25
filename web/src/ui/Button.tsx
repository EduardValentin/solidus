import type { ButtonHTMLAttributes } from 'react'

const VARIANTS = {
  plain: '',
  outline: 'border border-edge bg-control px-14 py-9 text-size-control max-tablet:px-8 max-tablet:text-size-note',
}

type Props = ButtonHTMLAttributes<HTMLButtonElement> & { variant?: keyof typeof VARIANTS }

export function Button({ variant = 'outline', className = '', type = 'button', ...rest }: Props) {
  return (
    <button
      type={type}
      className={`inline-flex items-center justify-center gap-9 rounded-control font-label enabled:hover:bg-hover enabled:hover:text-focus disabled:cursor-default disabled:text-muted ${VARIANTS[variant]} ${className}`}
      {...rest}
    />
  )
}
