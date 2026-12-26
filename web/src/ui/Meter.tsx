import { useId } from 'react'

/** How much of an amount is used. The bar fills at its limit; the words always carry the real amount. */
export function Meter({ label, words, value, max }: { label: string; words: string; value: number; max: number }) {
  const id = useId()
  return (
    <div className="grid gap-2">
      <div aria-hidden className="flex flex-wrap items-baseline justify-between gap-x-4 text-control">
        <span className="text-secondary">{label}</span>
        <span className="font-strong">{words}</span>
      </div>
      <progress
        id={id}
        aria-label={words}
        max={max}
        value={Math.min(value, max)}
        className="h-1.5 w-full appearance-none overflow-hidden rounded-full border-0 bg-raised forced-colors:appearance-auto [&::-moz-progress-bar]:bg-accent [&::-webkit-progress-bar]:bg-raised [&::-webkit-progress-value]:bg-accent"
      />
    </div>
  )
}
