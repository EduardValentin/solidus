import { SlidersHorizontal } from 'lucide-react'
import { useState, type ReactNode } from 'react'

import { Button, IconButton } from './Button.tsx'
import { Dialog } from './Dialog.tsx'
import { useIsPhone } from './useIsPhone.ts'

type Props<T> = {
  title: string
  value: T
  reset: T
  filtered: boolean
  onChange: (next: T) => void
  fields: (value: T, change: (next: T) => void, inline: boolean) => ReactNode
  children: ReactNode
}

export function FilterBar<T extends object>({ title, value, reset, filtered, onChange, fields, children }: Props<T>) {
  const phone = useIsPhone()
  const [draft, setDraft] = useState<T>()
  const close = () => setDraft(undefined)
  function apply(next: T) {
    onChange(next)
    close()
  }
  return (
    <div role="search" className="flex flex-wrap items-center gap-3">
      {children}
      {phone ? (
        <>
          <IconButton
            icon={SlidersHorizontal}
            label={filtered ? title + ', filtered' : title}
            pressed={filtered}
            aria-haspopup="dialog"
            onClick={() => setDraft(value)}
          />
          {draft && (
            <Dialog
              open
              title={title}
              onClose={close}
              footer={
                <>
                  <Button onClick={() => apply(reset)}>Reset</Button>
                  <Button variant="primary" onClick={() => apply(draft)}>
                    Apply
                  </Button>
                </>
              }
            >
              <div className="grid gap-4">{fields(draft, setDraft, false)}</div>
            </Dialog>
          )}
        </>
      ) : (
        fields(value, onChange, true)
      )}
    </div>
  )
}
