import { cva } from 'class-variance-authority'
import type { ReactNode } from 'react'
import { Link, type To } from 'react-router'

const row = cva(
  'relative grid min-w-0 items-center gap-x-3 gap-y-1 border-rule px-4 py-3 text-control not-first:border-t focus-within:bg-raised hover:bg-raised medium:gap-x-4 medium:px-5',
  {
    variants: {
      variant: {
        standard: 'min-h-13 grid-cols-[auto_1fr_auto_auto]',
        run: 'min-h-16 grid-cols-[1fr_auto] wide:grid-cols-[1fr_1fr_1fr_1fr_auto]',
        directory:
          'min-h-19 grid-cols-[auto_1fr_auto_auto] max-[370px]:grid-cols-[auto_1fr_auto] wide:grid-cols-[2.75rem_1.5fr_.7fr_.8fr_.6fr_1fr_1fr]',
      },
    },
  },
)

type Props = {
  variant?: 'standard' | 'run' | 'directory'
  leading?: ReactNode
  title: ReactNode
  detail?: ReactNode
  to?: To
  onChoose?: () => void
  trend?: ReactNode
  amount?: ReactNode
  change?: ReactNode
  meta?: ReactNode
  trailing?: ReactNode
}

export function ListRow({
  variant = 'standard',
  title,
  detail,
  to,
  onChoose,
  leading,
  trend,
  amount,
  change,
  meta,
  trailing,
}: Props) {
  const identity = (
    <>
      <span className="block text-body font-[550]">{title}</span>
      {detail && <span className="block text-caption text-secondary">{detail}</span>}
    </>
  )
  return (
    <li className={row({ variant })}>
      {variant !== 'run' && <div className="relative z-10 empty:-mr-3">{leading}</div>}
      <div className="min-w-0">
        {to ? (
          <Link to={to} className="after:absolute after:inset-0">
            {identity}
          </Link>
        ) : onChoose ? (
          <button type="button" className="text-left after:absolute after:inset-0" onClick={onChoose}>
            {identity}
          </button>
        ) : (
          identity
        )}
      </div>
      {variant === 'directory' && <div className="max-[370px]:hidden">{trend}</div>}
      <div className={variant === 'run' ? 'font-medium max-wide:row-start-2' : 'text-right font-medium'}>
        {amount}
        {variant === 'directory' && <span className="block text-caption wide:hidden">{change}</span>}
      </div>
      {variant !== 'standard' && (
        <>
          <div
            className={
              variant === 'directory'
                ? 'hidden text-right wide:block'
                : 'text-secondary max-wide:row-start-2 max-wide:text-right'
            }
          >
            {change}
          </div>
          <div
            className={
              variant === 'directory'
                ? 'text-caption text-secondary max-wide:col-[2/-2]'
                : 'text-secondary max-wide:text-caption'
            }
          >
            {meta}
          </div>
        </>
      )}
      <div
        className={
          variant === 'run'
            ? 'relative z-10 justify-self-end max-wide:col-start-2 max-wide:row-start-1'
            : 'relative z-10 justify-self-end'
        }
      >
        {trailing}
      </div>
    </li>
  )
}
