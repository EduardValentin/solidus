import { cva, cx, type VariantProps } from 'class-variance-authority'
import { LoaderCircle, type LucideIcon } from 'lucide-react'
import { useId, type ComponentProps } from 'react'
import { Link } from 'react-router'

const action = cva(
  'hit relative inline-flex max-w-full items-center justify-center gap-2 rounded-control px-3 py-2 text-control font-strong aria-disabled:cursor-default aria-disabled:opacity-50 aria-busy:opacity-100 pressing:bg-tint pressing:text-ink pressing:ring-2 pressing:ring-accent pressing:ring-inset',
  {
    variants: {
      variant: {
        primary: 'bg-accent text-canvas over:bg-accent-hover focus-visible:ring-2 focus-visible:ring-canvas',
        secondary: 'bg-raised over:bg-hover',
        plain: 'text-accent over:bg-hover',
        destructive: 'bg-raised text-loss over:bg-hover',
      },
    },
    defaultVariants: { variant: 'secondary' },
  },
)

type Action = VariantProps<typeof action> & { icon?: LucideIcon; trailing?: LucideIcon }
type Props = Action & ComponentProps<'button'> & { pending?: boolean; unavailable?: boolean | string; size?: 'compact' }

export function Button({
  variant,
  icon: Icon,
  trailing: End,
  pending,
  unavailable,
  size,
  className,
  children,
  type = 'button',
  ...rest
}: Props) {
  const reasonId = useId()
  const reason = typeof unavailable === 'string' && unavailable
  const blocked = pending || !!unavailable || rest['aria-disabled'] === true || rest['aria-disabled'] === 'true'
  const compact = size === 'compact'
  return (
    <>
      <button
        type={type}
        className={action({
          variant,
          className: cx(compact && '@max-actions:px-2 @max-plot:group-[.packed]:px-1', className),
        })}
        {...rest}
        aria-busy={pending || undefined}
        aria-disabled={blocked || rest['aria-disabled']}
        aria-describedby={[rest['aria-describedby'], reason && reasonId].filter(Boolean).join(' ') || undefined}
        onClick={blocked ? (event) => event.preventDefault() : rest.onClick}
      >
        {pending && <LoaderCircle aria-hidden size={18} className="absolute animate-spin" />}
        <span className={cx('inline-flex items-center gap-2', pending && 'opacity-0')}>
          {Icon && (
            <Icon
              aria-hidden
              size={18}
              className={compact ? '@max-range:hidden @max-plot:group-[.packed]:hidden' : undefined}
            />
          )}
          {children}
          {End && <End aria-hidden size={18} />}
        </span>
      </button>
      {reason && (
        <span id={reasonId} className={variant === 'plain' ? 'sr-only' : 'block text-caption text-quiet'}>
          {reason}
        </span>
      )}
    </>
  )
}

export function ButtonLink({
  variant,
  icon: Icon,
  trailing: End,
  className,
  children,
  ...rest
}: Action & ComponentProps<typeof Link>) {
  return (
    <Link className={action({ variant, className })} {...rest}>
      {Icon && <Icon aria-hidden size={18} />}
      {children}
      {End && <End aria-hidden size={18} />}
    </Link>
  )
}

type IconProps = Omit<ComponentProps<'button'>, 'children'> & {
  label: string
  icon: LucideIcon
  variant?: 'quiet' | 'destructive'
  pressed?: boolean
}

export function IconButton({ label, icon: Icon, variant = 'quiet', pressed, className, ...rest }: IconProps) {
  return (
    <button
      type="button"
      aria-label={label}
      title={label}
      aria-pressed={pressed}
      {...rest}
      className={cx(
        'hit inline-grid shrink-0 place-items-center rounded-control over:bg-hover pressing:bg-tint aria-pressed:bg-tint aria-pressed:text-accent',
        variant === 'quiet' ? 'text-secondary over:text-ink' : 'text-loss',
        className,
      )}
    >
      <Icon aria-hidden size={20} />
    </button>
  )
}
