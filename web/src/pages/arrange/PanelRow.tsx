import type { HTMLAttributes, KeyboardEvent } from 'react'

import { Button } from '../../ui/Button.tsx'

export type MoveControl = 'handle' | 'up' | 'down'

type Props = {
  title: string
  index: number
  count: number
  selected: boolean
  /** How far the row is dragged from its place; null when it is not. */
  offset: number | null
  destination: boolean
  handleProps: HTMLAttributes<HTMLButtonElement>
  onSelect: () => void
  onMove: (to: number, control: MoveControl) => void
}

const STEPS: Record<string, number> = { ArrowUp: -1, ArrowDown: 1 }

export function PanelRow({
  title,
  index,
  count,
  selected,
  offset,
  destination,
  handleProps,
  onSelect,
  onMove,
}: Props) {
  function moveWithArrows(event: KeyboardEvent) {
    const step = STEPS[event.key]
    if (!step) return
    event.preventDefault()
    onMove(index + step, 'handle')
  }

  const surface = selected ? 'relative z-2 border-accent bg-picked' : 'border-border bg-panel'
  const outline = destination ? '[outline:var(--space-2)_dashed_var(--color-accent)]' : ''

  return (
    <li
      style={offset === null ? undefined : { transform: `translateY(${offset}px)` }}
      className={`flex items-center gap-8 rounded-control border px-6 py-5 text-size-control max-tablet:p-4 max-tablet:text-size-note ${surface} ${outline}`}
    >
      <Button
        variant="secondary"
        data-control="handle"
        aria-label={`Move ${title}`}
        aria-keyshortcuts="ArrowUp ArrowDown"
        aria-pressed={selected}
        className="shrink-0 cursor-grab touch-pan-y text-accent select-none [-webkit-touch-callout:none]"
        onClick={onSelect}
        onKeyDown={moveWithArrows}
        {...handleProps}
      >
        <svg
          aria-hidden="true"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="3"
          strokeLinecap="round"
          strokeLinejoin="round"
          className="w-icon"
        >
          <path d="M8 5h.3M16 5h.3M8 12h.3M16 12h.3M8 19h.3M16 19h.3" />
        </svg>
      </Button>
      <small className="text-size-note text-muted max-tablet:sr-only">{index + 1}</small>
      <b className="min-w-0">{title}</b>
      <div className="ml-auto flex shrink-0 items-center gap-8">
        <Button
          variant="secondary"
          data-control="up"
          aria-label={`Move ${title} up`}
          disabled={index === 0}
          onClick={() => onMove(index - 1, 'up')}
        >
          ↑
        </Button>
        <Button
          variant="secondary"
          data-control="down"
          aria-label={`Move ${title} down`}
          disabled={index === count - 1}
          onClick={() => onMove(index + 1, 'down')}
        >
          ↓
        </Button>
      </div>
    </li>
  )
}
