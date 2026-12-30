import { ArrowUp, LoaderCircle } from 'lucide-react'
import { useId } from 'react'

type Props = {
  label: string
  contextId?: string
  placeholder: string
  value: string
  onChange: (value: string) => void
  action: string
  pending?: boolean
  busyId?: string
}

export function Composer({ label, contextId, placeholder, value, onChange, action, pending, busyId }: Props) {
  const id = useId()
  const unavailable = pending || !!busyId || !value.trim()
  return (
    <div className="flex min-w-0 items-center gap-2 rounded-sheet border border-edge bg-canvas p-2 pl-4 transition-colors focus-within:border-accent focus-within:ring-2 focus-within:ring-accent/20">
      <label className="min-w-0 flex-1">
        <span id={contextId ? id : undefined} className="sr-only">{label}</span>
        <textarea
          aria-labelledby={contextId ? `${id} ${contextId}` : undefined}
          rows={1}
          required
          placeholder={placeholder}
          value={value}
          onChange={(event) => onChange(event.target.value)}
          className="block field-sizing-content max-h-44 min-h-11 w-full resize-none bg-transparent py-2.5 text-body text-ink outline-none focus-visible:outline-none wide:min-h-9 wide:py-1.5 pointer-coarse:min-h-11 pointer-coarse:py-2.5"
        />
      </label>
      <button
        type="submit"
        title={action}
        aria-disabled={unavailable || undefined}
        aria-busy={pending || undefined}
        aria-describedby={busyId}
        onClick={unavailable ? (event) => event.preventDefault() : undefined}
        className="hit grid shrink-0 place-items-center rounded-full bg-accent text-canvas hover:bg-accent-hover aria-disabled:cursor-default aria-disabled:bg-raised aria-disabled:text-quiet"
      >
        <span className="sr-only">{action}</span>
        {pending ? <LoaderCircle aria-hidden size={18} className="animate-spin" /> : <ArrowUp aria-hidden size={20} />}
      </button>
    </div>
  )
}
