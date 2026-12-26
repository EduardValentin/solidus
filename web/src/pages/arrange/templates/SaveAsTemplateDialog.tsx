import { useId, useState, type FormEvent } from 'react'

import { useSaveAsTemplate } from '../../../api/templates.ts'
import { Refusal } from '../../../features/runs/Refusal.tsx'
import { Button } from '../../../ui/Button.tsx'
import { Dialog } from '../../../ui/Dialog.tsx'
import { counted } from '../../../ui/format.ts'
import { Field } from '../../../ui/Field.tsx'

type Props = {
  ticker: string
  unsaved: boolean
  /** How many panels the saved page hides; a template holds none of them. */
  hiddenCount: number
  /** Called once it is closed, with the template the company is to use, if any. */
  onClose: (use?: number) => void
}

const takeFocus = (element: HTMLElement | null) => element?.focus()

export function SaveAsTemplateDialog({ ticker, unsaved, hiddenCount, onClose }: Props) {
  const save = useSaveAsTemplate(ticker)
  const [name, setName] = useState('')
  const saved = save.data
  const form = useId()

  function submit(event: FormEvent) {
    event.preventDefault()
    if (!save.isPending) save.mutate(name)
  }

  const hidden = counted(hiddenCount, 'panel, which is', 'panels, which are')

  return (
    <Dialog
      open
      title="Save this page as a template"
      onClose={() => onClose()}
      footer={
        saved ? (
          <Button variant="primary" onClick={() => onClose(saved.id)}>
            Use this template for {ticker}
          </Button>
        ) : (
          <Button type="submit" variant="primary" form={form} pending={save.isPending}>
            Save as template
          </Button>
        )
      }
    >
      <div className="grid gap-3">
        {saved ? (
          <>
            <p ref={takeFocus} tabIndex={-1}>
              {saved.name} was saved
              {saved.not_copied.length === 0
                ? ` with every panel ${hiddenCount > 0 ? 'the page shows' : 'of the page'}.`
                : `. ${counted(saved.not_copied.length, 'panel was', 'panels were')} not copied:`}
            </p>
            {saved.not_copied.length > 0 && (
              <ul className="list-disc pl-5">
                {saved.not_copied.map(({ key, reason }) => (
                  <li key={key}>{reason}</li>
                ))}
              </ul>
            )}
            {hiddenCount > 0 && (
              <p>
                {unsaved
                  ? `The saved page hid ${counted(hiddenCount, 'panel, which was', 'panels, which were')} left out.`
                  : `${counted(hiddenCount, 'hidden panel was', 'hidden panels were')} left out.`}
              </p>
            )}
            {unsaved && <p>Using it discards the unsaved changes on this page.</p>}
          </>
        ) : (
          <>
            {unsaved && <p>The unsaved changes are not in the template. Save them first to include them.</p>}
            {hiddenCount > 0 && (
              <p>
                {unsaved
                  ? `The saved page hides ${hidden} left out of the template.`
                  : hiddenCount === 1
                    ? '1 hidden panel is left out of the template. To include it, restore it and press Done first.'
                    : `${hiddenCount} hidden panels are left out of the template. To include them, restore them and press Done first.`}
              </p>
            )}
            <form id={form} onSubmit={submit}>
              <Field label="Name" value={name} onChange={(event) => setName(event.target.value)} />
            </form>
            <Refusal error={save.error} />
          </>
        )}
      </div>
    </Dialog>
  )
}
