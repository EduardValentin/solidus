import { useState } from 'react'

import { useSaveAsTemplate } from '../../../api/templates.ts'
import { Button } from '../../../ui/Button.tsx'
import { counted } from '../../../ui/format.ts'
import { Field } from '../../../ui/Field.tsx'
import { FormDialog } from '../../../ui/FormDialog.tsx'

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

  const hidden = counted(hiddenCount, 'panel, which is', 'panels, which are')

  return (
    <FormDialog
      title="Save this page as a template"
      action="Save as template"
      onClose={() => onClose()}
      onSubmit={() => save.mutate(name)}
      pending={save.isPending}
      error={save.error}
      done={
        saved && {
          footer: (
            <Button variant="primary" onClick={() => onClose(saved.id)}>
              Use this template for {ticker}
            </Button>
          ),
          content: (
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
          ),
        }
      }
    >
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
      <Field label="Name" value={name} onChange={(event) => setName(event.target.value)} />
    </FormDialog>
  )
}
