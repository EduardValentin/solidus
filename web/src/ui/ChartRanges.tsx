type Props = {
  years: number[]
  active: number | null | undefined
  choose: (years: number | null) => void
}

export function ChartRanges({ years, active, choose }: Props) {
  return (
    <div role="group" aria-label="Chart range" className="flex text-control font-medium text-secondary">
      {[...years, null].map((n) => (
        <button
          type="button"
          key={n ?? 'all'}
          className="hit group"
          aria-pressed={active === n}
          onClick={() => choose(n)}
        >
          <span className="block rounded-control py-1 group-hover:bg-raised group-aria-pressed:bg-tint group-aria-pressed:text-accent">
            {n ? n + 'Y' : 'All'}
          </span>
        </button>
      ))}
    </div>
  )
}
