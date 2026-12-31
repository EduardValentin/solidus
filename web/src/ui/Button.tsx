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
        secondary: 'bg-raised ring-1 ring-inset ring-ink/10 over:bg-hover over:ring-ink/20',
        accent: 'bg-tint text-accent ring-1 ring-inset ring-accent/20 over:bg-selected aria-expanded:bg-accent aria-expanded:text-canvas',
        plain: 'text-accent over:bg-hover',
        destructive: 'bg-raised text-loss over:bg-hover',
      },
    },
    defaultVariants: { variant: 'secondary' },
  },
)

type Action = VariantProps<typeof action> & { icon?: LucideIcon; trailing?: LucideIcon }
type Control = ComponentProps<'button'> & { pending?: boolean; unavailable?: boolean | string; hideReason?: boolean }
type Props = Action & Control & { size?: 'compact' }

function useControl({ pending, unavailable, hideReason, ...rest }: Control) {
  const id = useId()
  const reason = typeof unavailable === 'string' && unavailable
  const blocked = pending || !!unavailable || rest['aria-disabled'] === true || rest['aria-disabled'] === 'true'
  return {
    button: {
      ...rest,
      'aria-busy': pending || undefined,
      'aria-disabled': blocked || rest['aria-disabled'],
      'aria-describedby': [rest['aria-describedby'], reason && id].filter(Boolean).join(' ') || undefined,
      onClick: blocked ? (event: React.MouseEvent) => event.preventDefault() : rest.onClick,
    },
    description: reason && (
      <span id={id} hidden={hideReason} className="text-caption text-quiet">
        {reason}
      </span>
    ),
  }
}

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
  const { button, description } = useControl({ pending, unavailable, ...rest })
  const compact = size === 'compact'
  return (
    <>
      <button
        type={type}
        className={action({
          variant,
          className: cx(compact && '@max-actions:px-2 @max-plot:group-[.packed]:px-1', className),
        })}
        {...button}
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
      {description}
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

type IconProps = Omit<Control, 'children'> & {
  label: string
  icon: LucideIcon
  variant?: 'quiet' | 'destructive' | 'target'
  pressed?: boolean
}

export function IconButton({ label, icon: Icon, variant = 'quiet', pressed, className, pending, ...rest }: IconProps) {
  const { button, description } = useControl({ pending, ...rest })
  return (
    <>
      <button
        type="button"
        aria-label={label}
        title={variant === 'target' ? undefined : label}
        aria-pressed={pressed}
        {...button}
        className={cx(
          'hit inline-grid shrink-0 place-items-center rounded-control over:bg-hover pressing:bg-tint aria-pressed:bg-tint aria-pressed:text-accent aria-disabled:cursor-default aria-disabled:opacity-50 aria-busy:opacity-100',
          variant === 'target'
            ? 'absolute inset-0 w-full cursor-pointer scroll-my-28 justify-items-end bg-accent/5 pr-2 text-accent ring-1 ring-accent/50 over:bg-accent/15 over:ring-2 over:ring-accent focus-visible:bg-accent/15'
            : variant === 'quiet' ? 'text-secondary over:text-ink' : 'text-loss',
          className,
        )}
      >
        {pending ? <LoaderCircle aria-hidden size={20} className="animate-spin" /> : <Icon aria-hidden size={20} />}
      </button>
      {description}
    </>
  )
}
