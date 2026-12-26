import { useId, useState, type FormEvent } from 'react'

import { useCreateTemplate, type TemplateSummary } from '../../api/templates.ts'
import { Refusal } from '../../features/runs/Refusal.tsx'
import { Button } from '../../ui/Button.tsx'
import { Dialog } from '../../ui/Dialog.tsx'
import { Field } from '../../ui/Field.tsx'
import { Notice } from '../../ui/Notice.tsx'
import { alreadyExists } from './sentences.ts'

type Props = { source: TemplateSummary; announce: (sentence: string) => void; onClose: () => void }

export function CopyTemplateDialog({ source, announce, onClose }: Props) {
  const create = useCreateTemplate()
  const [name, setName] = useState('')
  const form = useId()

  function submit(event: FormEvent) {
    event.preventDefault()
    if (create.isPending) return
    create.mutateAsync({ name, copy_of: source.id }).then(
      (answer) => {
        if (!answer.created) return
        announce(`${answer.name} was created as a copy of ${source.name}.`)
        onClose()
      },
      () => {},
    )
  }

  return (
    <Dialog
      open
      title={`Copy ${source.name}`}
      onClose={onClose}
      footer={
        <Button type="submit" variant="primary" form={form} pending={create.isPending}>
          Copy template
        </Button>
      }
    >
      <div className="grid gap-3">
        <form id={form} onSubmit={submit}>
          <Field label="Name for the copy" value={name} onChange={(event) => setName(event.target.value)} />
        </form>
        <Notice role="status">{create.data?.created === false && alreadyExists(create.data.name)}</Notice>
        <Refusal error={create.error} />
      </div>
    </Dialog>
  )
}
