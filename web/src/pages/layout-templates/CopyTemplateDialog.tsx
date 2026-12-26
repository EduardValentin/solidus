import { useState } from 'react'

import { useCreateTemplate, type TemplateSummary } from '../../api/templates.ts'
import { FormDialog } from '../../ui/FormDialog.tsx'
import { Field } from '../../ui/Field.tsx'
import { Notice } from '../../ui/Notice.tsx'
import { alreadyExists } from './sentences.ts'

type Props = { source: TemplateSummary; announce: (sentence: string) => void; onClose: () => void }

export function CopyTemplateDialog({ source, announce, onClose }: Props) {
  const create = useCreateTemplate()
  const [name, setName] = useState('')

  function submit() {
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
    <FormDialog
      title={`Copy ${source.name}`}
      action="Copy template"
      onClose={onClose}
      onSubmit={submit}
      pending={create.isPending}
      error={create.error}
    >
      <Field label="Name for the copy" value={name} onChange={(event) => setName(event.target.value)} />
      <Notice role="status">{create.data?.created === false && alreadyExists(create.data.name)}</Notice>
    </FormDialog>
  )
}
