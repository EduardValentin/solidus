import { SlidersHorizontal } from 'lucide-react'
import { useId, useState, type ReactNode } from 'react'

import { Button, IconButton } from './Button.tsx'
import { Dialog } from './Dialog.tsx'
import { useIsPhone } from './useIsPhone.ts'

type Props<T> = {
  title: string
  value: T
  reset: T
  onChange: (next: T) => void
  fields: (props: { value: T; onChange: (next: T) => void; inline: boolean }) => ReactNode
  children: ReactNode
}

export function FilterBar<T extends object>({ title, value, reset, onChange, fields, children }: Props<T>) {
  const phone = useIsPhone()
  const form = useId()
  const filtered = Object.keys(reset).some((key) => value[key as keyof T] !== reset[key as keyof T])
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
                  <Button variant="primary" type="submit" form={form}>
                    Apply
                  </Button>
                </>
              }
            >
              <form
                id={form}
                className="grid gap-4"
                onSubmit={(event) => {
                  event.preventDefault()
                  apply(draft)
                }}
              >
                {fields({ value: draft, onChange: setDraft, inline: false })}
              </form>
            </Dialog>
          )}
        </>
      ) : (
        fields({ value, onChange, inline: true })
      )}
    </div>
  )
}
