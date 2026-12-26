import { cx } from 'class-variance-authority'
import { ChevronDown, LoaderCircle, Search } from 'lucide-react'
import { useId, type ComponentProps, type ReactNode } from 'react'

type Label = { label: string; hideLabel?: boolean; error?: string; className?: string }
type FieldProps = Label & { unit?: string } & (
    | ({ type?: 'text' | 'search' | 'number' } & ComponentProps<'input'>)
    | ({ type: 'textarea' } & ComponentProps<'textarea'>)
  )

function FieldLabel({ label, hideLabel, className, error, id, children }: Label & { id: string; children: ReactNode }) {
  return (
    <div data-ui="" className={cx('grid content-start min-w-0 max-w-full gap-1 text-control', className)}>
      <label id={id + '-label'} htmlFor={id} className={hideLabel ? 'sr-only' : 'font-medium text-secondary'}>
        {label}
      </label>
      <div
        className={cx(
          'relative flex min-h-11 items-center gap-2 rounded-control border bg-canvas text-body focus-within:outline-2 focus-within:outline-offset-2 focus-within:outline-accent wide:min-h-10 pointer-coarse:min-h-11',
          error ? 'border-loss' : 'border-edge',
        )}
      >
        {children}
      </div>
      {error && (
        <span id={id + '-error'} role="alert" className="text-loss">
          {error}
        </span>
      )}
    </div>
  )
}

const control =
  'min-w-0 w-full self-stretch rounded-control bg-transparent px-3 py-2 outline-none focus-visible:outline-none'

export function Field({ label, hideLabel, className, error, unit, ...props }: FieldProps) {
  const generated = useId()
  const id = props.id ?? generated
  const common = {
    id,
    'aria-invalid': error ? true : props['aria-invalid'],
    'aria-describedby':
      [props['aria-describedby'], error && id + '-error', unit && id + '-unit'].filter(Boolean).join(' ') || undefined,
  }
  return (
    <FieldLabel {...{ label, hideLabel, error, className, id }}>
      {props.type === 'search' && (
        <Search aria-hidden size={18} className="pointer-events-none absolute left-3 text-quiet" />
      )}
      {props.type === 'textarea' ? (
        <textarea data-ui="" {...props} {...common} className={control} />
      ) : (
        <input data-ui="" {...props} {...common} className={cx(control, props.type === 'search' && 'pl-10')} />
      )}
      {unit && (
        <span id={id + '-unit'} className="shrink-0 pr-3 text-control text-secondary">
          {unit}
        </span>
      )}
    </FieldLabel>
  )
}

export function Select({
  label,
  hideLabel,
  error,
  loading,
  className,
  ...props
}: Label & ComponentProps<'select'> & { loading?: boolean }) {
  const generated = useId()
  const id = props.id ?? generated
  return (
    <FieldLabel {...{ label, hideLabel, error, className, id }}>
      <select
        data-ui=""
        {...props}
        id={id}
        aria-busy={loading}
        disabled={loading || props.disabled}
        aria-invalid={error ? true : props['aria-invalid']}
        aria-describedby={[props['aria-describedby'], error && id + '-error'].filter(Boolean).join(' ') || undefined}
        className={cx(control, 'appearance-none pr-9 forced-colors:appearance-auto')}
      >
        {loading ? <option>Loading…</option> : props.children}
      </select>
      <span className="pointer-events-none absolute right-3 text-secondary forced-colors:hidden">
        {loading ? (
          <LoaderCircle aria-hidden size={18} className="animate-spin" />
        ) : (
          <ChevronDown aria-hidden size={18} />
        )}
      </span>
    </FieldLabel>
  )
}
