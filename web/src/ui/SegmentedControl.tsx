import { cx } from 'class-variance-authority'
import { useId } from 'react'

type Props<T extends string> = {
  label: string
  options: readonly { label: string; value: T; disabled?: boolean }[]
  value: T | null
  onChange: (value: T) => void
  equal?: boolean
  showLabel?: boolean
}

export function SegmentedControl<T extends string>({ label, options, value, onChange, equal, showLabel }: Props<T>) {
  const name = useId()
  const control = (
    <fieldset className={cx('flex min-w-0 items-center rounded-control bg-canvas ring-1 ring-inset ring-rule px-[3px]', !equal && 'w-fit')}>
      <legend className="sr-only">{label}</legend>
      {options.map((option) => (
        <label
          key={option.value}
          className={cx('hit flex items-stretch py-[3px] has-disabled:opacity-50', equal && 'flex-1')}
        >
          <input
            className="peer sr-only"
            type="radio"
            name={name}
            value={option.value}
            checked={value === option.value}
            disabled={option.disabled}
            onChange={() => onChange(option.value)}
          />
          <span className="flex flex-1 items-center justify-center rounded-inner px-3 text-control max-small:px-1.5 font-strong text-secondary peer-enabled:cursor-pointer peer-enabled:hover:text-ink peer-checked:bg-tint peer-checked:text-accent peer-checked:ring-1 peer-checked:ring-inset peer-checked:ring-accent/20 peer-focus-visible:outline-2 peer-focus-visible:outline-accent">
            {option.label}
          </span>
        </label>
      ))}
    </fieldset>
  )
  if (!showLabel) return control
  return (
    <div className="grid min-w-0 gap-1">
      <span aria-hidden className="text-control font-medium text-secondary">
        {label}
      </span>
      {control}
    </div>
  )
}
