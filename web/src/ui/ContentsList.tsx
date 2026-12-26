import { Link, type To } from 'react-router'

type Props = {
  label: string
  items: { key: string; label: string; to: To }[]
  current: string | undefined
  onChoose?: () => void
}

/** The parts of a long read by name, the open one marked. */
export function ContentsList({ label, items, current, onChoose }: Props) {
  return (
    <nav aria-label={label}>
      <ul className="border-l border-rule">
        {items.map((item) => (
          <li key={item.key}>
            <Link
              to={item.to}
              onClick={onChoose}
              aria-current={item.key === current ? 'location' : undefined}
              className="-ml-px flex min-h-11 items-center border-l-2 border-transparent px-3 py-2 text-control text-secondary hover:bg-hover hover:text-ink focus-visible:-outline-offset-2 aria-[current=location]:border-accent aria-[current=location]:bg-tint aria-[current=location]:text-accent wide:min-h-9 pointer-coarse:min-h-11"
            >
              {item.label}
            </Link>
          </li>
        ))}
      </ul>
    </nav>
  )
}
