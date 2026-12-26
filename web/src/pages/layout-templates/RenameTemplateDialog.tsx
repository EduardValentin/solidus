import { useState } from 'react'

import { useUpdateTemplate, type TemplateSummary } from '../../api/templates.ts'
import { FormDialog } from '../../ui/FormDialog.tsx'
import { Field } from '../../ui/Field.tsx'

type Props = { template: TemplateSummary; announce: (sentence: string) => void; onClose: () => void }

export function RenameTemplateDialog({ template, announce, onClose }: Props) {
  const update = useUpdateTemplate()
  const [name, setName] = useState(template.name)

  function submit() {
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
    <FormDialog
      title={`Rename ${template.name}`}
      action="Rename"
      onClose={onClose}
      onSubmit={submit}
      pending={update.isPending}
      error={update.error}
    >
      <Field label="Name" value={name} onChange={(event) => setName(event.target.value)} />
    </FormDialog>
  )
}
