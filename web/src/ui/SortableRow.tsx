import { cx } from 'class-variance-authority'
import { ArrowDown, ArrowUp, GripVertical } from 'lucide-react'
import type { ComponentProps, HTMLAttributes, KeyboardEvent, Ref } from 'react'

import { IconButton } from './Button.tsx'

export function SortableList({ ref, ...props }: ComponentProps<'ol'> & { ref?: Ref<HTMLOListElement> }) {
  return <ol ref={ref} {...props} className="relative rounded-panel border border-rule bg-surface" />
}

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
  onPick: () => void
  onOpen: () => void
  onMove: (to: number, control: MoveControl) => void
}

const STEPS: Record<string, number> = { ArrowUp: -1, ArrowDown: 1 }

export function SortableRow({ title, index, count, selected, offset, destination, handleProps, onPick, onOpen, onMove }: Props) {
  function moveWithArrows(event: KeyboardEvent) {
    const step = STEPS[event.key]
    if (!step) return
    event.preventDefault()
    onMove(index + step, 'handle')
  }

  return (
    <li
      style={offset === null ? undefined : { transform: `translateY(${offset}px)` }}
      className={cx(
        'flex items-center gap-1 border-rule p-1 first:rounded-t-panel last:rounded-b-panel not-first:border-t',
        selected ? 'bg-tint ring-1 ring-accent ring-inset' : 'bg-surface',
        offset !== null && 'relative z-10 shadow-floating',
        destination && 'outline-2 -outline-offset-2 outline-accent outline-dashed',
      )}
    >
      <IconButton
        icon={GripVertical}
        label={`Move ${title}`}
        data-control="handle"
        aria-keyshortcuts="ArrowUp ArrowDown"
        pressed={selected}
        className="cursor-grab touch-pan-y select-none [-webkit-touch-callout:none]"
        onClick={onPick}
        onKeyDown={moveWithArrows}
        {...handleProps}
      />
      <button
        type="button"
        data-ui=""
        aria-current={selected || undefined}
        className="hit min-w-0 flex-1 rounded-control px-2 py-2 text-left text-control font-[550] focus-visible:-outline-offset-2"
        onClick={onOpen}
      >
        {title}
      </button>
      <IconButton
        icon={ArrowUp}
        label={`Move ${title} up`}
        data-control="up"
        disabled={index === 0}
        className="disabled:opacity-30"
        onClick={() => onMove(index - 1, 'up')}
      />
      <IconButton
        icon={ArrowDown}
        label={`Move ${title} down`}
        data-control="down"
        disabled={index === count - 1}
        className="disabled:opacity-30"
        onClick={() => onMove(index + 1, 'down')}
      />
    </li>
  )
}
