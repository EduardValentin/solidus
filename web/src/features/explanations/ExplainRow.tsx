import { useRef, useState, type KeyboardEvent, type ReactNode } from 'react'

import { Button } from '../../ui/Button.tsx'
import { VisuallyHidden } from '../../ui/VisuallyHidden.tsx'
import { FigureExplanationContent, type ExplainedFigureRef } from './FigureExplanationContent.tsx'

type Props = {
  /** The figure the row stands for, or null when it stands for none and has no control. */
  explained: ExplainedFigureRef | null
  label: string
  heading?: ReactNode
  headingClass: string
  columns: number
  children: ReactNode
}

/** A table row whose header cell explains its figure in a row of its own, opened right after it. */
export function ExplainRow({ explained, label, heading = label, headingClass, columns, children }: Props) {
  const [open, setOpen] = useState(false)
  const control = useRef<HTMLButtonElement>(null)

  function closeOnEscape(event: KeyboardEvent) {
    if (event.key !== 'Escape' || !open) return
    event.preventDefault()
    setOpen(false)
    control.current?.focus()
  }

  return (
    <>
      <tr>
        <th scope="row" data-label={label.trim()} className={headingClass}>
          <span className="flex items-center">
            <span className={`min-w-0 ${explained ? 'max-tablet:min-w-phone-label' : ''}`}>{heading}</span>
            {explained && (
              <Button
                ref={control}
                variant="plain"
                className="-my-5 shrink-0 max-tablet:my-0 focus-visible:[outline-offset:calc(-1*var(--size-focus))]"
                aria-expanded={open}
                onClick={() => setOpen(!open)}
                onKeyDown={closeOnEscape}
              >
                <span aria-hidden="true">ⓘ</span>
                <VisuallyHidden>Explain {label}</VisuallyHidden>
              </Button>
            )}
          </span>
        </th>
        {children}
      </tr>
      {explained && open && (
        <tr>
          <td colSpan={columns} className="border-b border-border p-0">
            {/* eslint-disable-next-line jsx-a11y-x/no-static-element-interactions */}
            <div
              onKeyDown={closeOnEscape}
              className="sticky left-0 w-[100cqw] whitespace-normal p-14 text-left text-size-body"
            >
              <FigureExplanationContent {...explained} named={label} />
            </div>
          </td>
        </tr>
      )}
    </>
  )
}
