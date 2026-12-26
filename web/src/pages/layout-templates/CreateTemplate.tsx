import { Plus } from 'lucide-react'
import { useId, useState, type FormEvent } from 'react'

import { useCreateTemplate } from '../../api/templates.ts'
import { Refusal } from '../../features/runs/Refusal.tsx'
import { Button } from '../../ui/Button.tsx'
import { Dialog } from '../../ui/Dialog.tsx'
import { Field } from '../../ui/Field.tsx'
import { Notice } from '../../ui/Notice.tsx'
import { alreadyExists } from './sentences.ts'

export function CreateTemplate({ announce }: { announce: (sentence: string) => void }) {
  const create = useCreateTemplate()
  const [open, setOpen] = useState(false)
  const [name, setName] = useState('')
  const form = useId()

  function close() {
    setOpen(false)
    setName('')
    create.reset()
  }

  function submit(event: FormEvent) {
    event.preventDefault()
    if (create.isPending) return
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
      <Dialog
        open={open}
        title="Create a template"
        onClose={close}
        footer={
          <Button type="submit" variant="primary" form={form} pending={create.isPending}>
            Create
          </Button>
        }
      >
        <div className="grid gap-3">
          <form id={form} onSubmit={submit}>
            <Field label="Name" value={name} onChange={(event) => setName(event.target.value)} />
          </form>
          <Notice role="status">{create.data?.created === false && alreadyExists(create.data.name)}</Notice>
          <Refusal error={create.error} />
        </div>
      </Dialog>
    </>
  )
}
