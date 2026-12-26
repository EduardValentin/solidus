import { Plus } from 'lucide-react'
import { useState } from 'react'

import { useCreateTemplate } from '../../api/templates.ts'
import { Button } from '../../ui/Button.tsx'
import { FormDialog } from '../../ui/FormDialog.tsx'
import { Field } from '../../ui/Field.tsx'
import { Notice } from '../../ui/Notice.tsx'
import { alreadyExists } from './sentences.ts'

export function CreateTemplate({ announce }: { announce: (sentence: string) => void }) {
  const create = useCreateTemplate()
  const [open, setOpen] = useState(false)
  const [name, setName] = useState('')

  function close() {
    setOpen(false)
    setName('')
    create.reset()
  }

  function submit() {
    announce('')
    create.mutateAsync({ name }).then(
      (answer) => {
        if (!answer.created) return
        announce(`${answer.name} was created.`)
        close()
      },
      () => {},
    )
  }

  return (
    <>
      <Button variant="primary" icon={Plus} onClick={() => setOpen(true)}>
        Create template
      </Button>
      <FormDialog
        open={open}
        title="Create a template"
        action="Create"
        onClose={close}
        onSubmit={submit}
        pending={create.isPending}
        error={create.error}
      >
        <Field label="Name" value={name} onChange={(event) => setName(event.target.value)} />
        <Notice role="status">{create.data?.created === false && alreadyExists(create.data.name)}</Notice>
      </FormDialog>
    </>
  )
}
