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
    <label className="flex min-h-11 items-center gap-3 text-control has-disabled:text-quiet">
      <input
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

export function Choices({ legend, children }: { legend: string; children: ReactNode }) {
  return (
    <fieldset className="min-w-0">
      <legend className="font-semibold">{legend}</legend>
      <div className="divide-y divide-rule">{children}</div>
    </fieldset>
  )
}
