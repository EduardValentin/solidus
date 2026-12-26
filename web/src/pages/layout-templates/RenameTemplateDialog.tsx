import { useId, useState, type FormEvent } from 'react'

import { useUpdateTemplate, type TemplateSummary } from '../../api/templates.ts'
import { Refusal } from '../../features/runs/Refusal.tsx'
import { Button } from '../../ui/Button.tsx'
import { Dialog } from '../../ui/Dialog.tsx'
import { Field } from '../../ui/Field.tsx'

type Props = { template: TemplateSummary; announce: (sentence: string) => void; onClose: () => void }

export function RenameTemplateDialog({ template, announce, onClose }: Props) {
  const update = useUpdateTemplate()
  const [name, setName] = useState(template.name)
  const form = useId()

  function submit(event: FormEvent) {
    event.preventDefault()
    if (update.isPending) return
    announce('')
    update.mutateAsync({ id: template.id, name }).then(
      (answer) => {
        if (answer.name !== template.name) announce(`${template.name} was renamed to ${answer.name}.`)
        onClose()
      },
      () => {},
    )
  }

  return (
    <Dialog
      open
      title={`Rename ${template.name}`}
      onClose={onClose}
      footer={
        <Button type="submit" variant="primary" form={form} pending={update.isPending}>
          Rename
        </Button>
      }
    >
      <div className="grid gap-3">
        <form id={form} onSubmit={submit}>
          <Field label="Name" value={name} onChange={(event) => setName(event.target.value)} />
        </form>
        <Refusal error={update.error} />
      </div>
    </Dialog>
  )
}
