import { useId, type ComponentProps, type ReactNode } from 'react'

type Props = Omit<ComponentProps<'input'>, 'type' | 'ref'> & {
  type?: 'checkbox' | 'radio'
  label: ReactNode
  detail?: ReactNode
  mixed?: boolean
}

export function Check({ label, detail, type = 'checkbox', mixed = false, ...props }: Props) {
  const id = useId()
  return (
    <label data-ui="" className="flex min-h-11 items-center gap-3 text-control has-disabled:text-quiet">
      <input
        data-ui=""
        type={type}
        className="size-5 shrink-0 accent-accent"
        {...props}
        aria-describedby={detail ? id : props['aria-describedby']}
        ref={(input) => {
          if (input) input.indeterminate = mixed
        }}
      />
      <span>
        {label}
        {detail && (
          <span id={id} className="block text-caption text-quiet">
            {detail}
          </span>
        )}
      </span>
    </label>
  )
}
