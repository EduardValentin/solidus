import { cx } from 'class-variance-authority'
import { CircleCheck, CircleX, Info, TriangleAlert } from 'lucide-react'
import type { HTMLAttributes, ReactNode } from 'react'

const tones = {
  fine: [CircleCheck, 'text-gain'],
  watch: [TriangleAlert, 'text-warn'],
  concern: [CircleX, 'text-loss'],
  info: [Info, 'text-secondary'],
} as const

type Props = HTMLAttributes<HTMLDivElement> & { tone?: keyof typeof tones; action?: ReactNode }

export function Notice({ tone = 'info', className, children, action, role, ...rest }: Props) {
  const [Icon, color] = tones[tone]
  return (
    <div
      data-ui=""
      role={role ?? (tone === 'concern' ? 'alert' : tone === 'info' ? undefined : 'status')}
      {...rest}
      className={cx(
        'flex flex-wrap items-center gap-3 rounded-control bg-raised p-3 text-control empty:hidden',
        className,
      )}
    >
      {children && (
        <>
          <Icon aria-hidden size={18} className={color} />
          <div className="min-w-0 flex-1">{children}</div>
          {action}
        </>
      )}
    </div>
  )
}
