import { useState, type FormEvent } from 'react'

import { useCreateTemplate, type TemplateSummary } from '../../api/templates.ts'
import { Refusal } from '../../features/runs/Refusal.tsx'
import { Button } from '../../ui/Button.tsx'
import { Dialog } from '../../ui/Dialog.tsx'
import { Notice } from '../../ui/Notice.tsx'
import { TextField } from '../../ui/TextField.tsx'
import { alreadyExists } from './sentences.ts'

type Props = { source: TemplateSummary; announce: (sentence: string) => void; onClose: () => void }

/** Mounted while it is open; it closes itself first, so the focus returns to the button that opened it. */
export function CopyTemplateDialog({ source, announce, onClose }: Props) {
  const create = useCreateTemplate()
  const [name, setName] = useState('')
  const [open, setOpen] = useState(true)

  function submit(event: FormEvent) {
    event.preventDefault()
    if (create.isPending) return
    create.mutateAsync({ name, copy_of: source.id }).then(
      (answer) => {
        if (!answer.created) return
        announce(`${answer.name} was created as a copy of ${source.name}.`)
        setOpen(false)
      },
      () => {},
    )
  }

  return (
    <Dialog open={open} title={`Copy ${source.name}`} onClose={onClose}>
      <form className="flex flex-wrap items-center gap-9" onSubmit={submit}>
        <TextField label="Name for the copy" value={name} onChange={(e) => setName(e.target.value)} />
        <Button type="submit">Copy template</Button>
      </form>
      <Notice role="status">{create.data?.created === false && alreadyExists(create.data.name)}</Notice>
      <Refusal error={create.error} />
    </Dialog>
  )
}
