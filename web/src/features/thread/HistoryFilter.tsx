import { Search, X } from 'lucide-react'
import { createPortal } from 'react-dom'
import { createContext, useContext, useEffect, useRef, useState } from 'react'

import { IconButton } from '../../ui/Button.tsx'
import { Field } from '../../ui/Field.tsx'
import { SectionHeading } from '../../ui/Panel.tsx'

export const SearchSlot = createContext<HTMLElement | null>(null)

type Props = { value: string; onChange: (value: string) => void; compact?: boolean }

export function HistoryFilter({ value, onChange, compact }: Props) {
  const slot = useContext(SearchSlot)
  const [expanded, setExpanded] = useState(false)
  const field = useRef<HTMLInputElement>(null)
  const button = useRef<HTMLButtonElement>(null)
  useEffect(() => {
    if (expanded) field.current?.focus()
  }, [expanded])

  function close() {
    onChange('')
    setExpanded(false)
    button.current?.focus()
  }

  const toggle = compact && (
    <IconButton
      ref={button}
      label={expanded ? 'Close search' : 'Search questions'}
      icon={expanded && !slot ? X : Search}
      pressed={slot ? expanded : undefined}
      aria-expanded={expanded}
      onClick={() => expanded ? close() : setExpanded(true)}
    />
  )
  return (
    <div className="grid min-w-0 gap-2">
      {slot ? createPortal(toggle, slot) : (
        <SectionHeading title="Question history" size={compact ? 'group' : 'panel'} actions={toggle} />
      )}
      {(!compact || expanded) && (
        <Field
          ref={field}
          label="Filter"
          hideLabel
          type="search"
          placeholder="Filter questions and answers"
          value={value}
          onChange={(event) => onChange(event.target.value)}
          onKeyDown={(event) => {
            if (compact && event.key === 'Escape') {
              event.stopPropagation()
              close()
            }
          }}
        />
      )}
    </div>
  )
}
