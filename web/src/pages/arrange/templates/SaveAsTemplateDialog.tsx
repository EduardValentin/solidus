import { useRef, useState, type FormEvent } from 'react'

import { useSaveAsTemplate } from '../../../api/templates.ts'
import { Refusal } from '../../../features/runs/Refusal.tsx'
import { Button } from '../../../ui/Button.tsx'
import { Dialog } from '../../../ui/Dialog.tsx'
import { counted } from '../../../ui/format.ts'
import { TextField } from '../../../ui/TextField.tsx'

type Props = {
  ticker: string
  unsaved: boolean
  /** How many panels the saved page hides; a template holds none of them. */
  hiddenCount: number
  /** Called once it is closed, with the template the company is to use, if any. */
  onClose: (use?: number) => void
}

const takeFocus = (element: HTMLElement | null) => element?.focus()

/** Mounted while it is open; it closes itself first, so the focus returns to the button that opened it. */
export function SaveAsTemplateDialog({ ticker, unsaved, hiddenCount, onClose }: Props) {
  const save = useSaveAsTemplate(ticker)
  const [name, setName] = useState('')
  const [open, setOpen] = useState(true)
  const use = useRef<number>(undefined)
  const saved = save.data

  function submit(event: FormEvent) {
    event.preventDefault()
    if (!save.isPending) save.mutate(name)
  }

  function useSaved() {
    use.current = saved!.id
    setOpen(false)
  }

  return (
    <Dialog open={open} title="Save this page as a template" onClose={() => onClose(use.current)}>
      {saved ? (
        <>
          <p ref={takeFocus} tabIndex={-1} className="mb-14 focus:outline-none">
            {saved.name} was saved
            {saved.not_copied.length === 0
              ? ` with every panel ${hiddenCount > 0 ? 'the page shows' : 'of the page'}.`
              : `. ${counted(saved.not_copied.length, 'panel was', 'panels were')} not copied:`}
          </p>
          {saved.not_copied.length > 0 && (
            <ul className="mb-14 list-disc pl-20">
              {saved.not_copied.map(({ key, reason }) => (
                <li key={key}>{reason}</li>
              ))}
            </ul>
          )}
          {hiddenCount > 0 && (
            <p className="mb-14">
              {unsaved
                ? `The saved page hid ${counted(hiddenCount, 'panel, which was', 'panels, which were')} left out.`
                : `${counted(hiddenCount, 'hidden panel was', 'hidden panels were')} left out.`}
            </p>
          )}
          {unsaved && <p className="mb-14">Using it discards the unsaved changes on this page.</p>}
          <Button className="mr-9" onClick={useSaved}>
            Use this template for {ticker}
          </Button>
        </>
      ) : (
        <>
          {unsaved && (
            <p className="mb-14">The unsaved changes are not in the template. Save them first to include them.</p>
          )}
          {hiddenCount > 0 && (
            <p className="mb-14">
              {unsaved
                ? `The saved page hides ${counted(hiddenCount, 'panel, which is', 'panels, which are')} left out of the template.`
                : hiddenCount === 1
                ? '1 hidden panel is left out of the template. To include it, restore it and press Done first.'
                : `${hiddenCount} hidden panels are left out of the template. To include them, restore them and press Done first.`}
            </p>
          )}
          <form className="flex flex-wrap items-center gap-9" onSubmit={submit}>
            <TextField label="Name" value={name} onChange={(event) => setName(event.target.value)} />
            <Button type="submit">Save as template</Button>
          </form>
          <Refusal error={save.error} />
        </>
      )}
    </Dialog>
  )
}
