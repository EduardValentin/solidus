import { useState, type FormEvent } from 'react'

import { useCreateTemplate } from '../../api/templates.ts'
import { Refusal } from '../../features/runs/Refusal.tsx'
import { boxStyle } from '../../ui/boxStyle.ts'
import { Button } from '../../ui/Button.tsx'
import { TextField } from '../../ui/TextField.tsx'
import { alreadyExists } from './sentences.ts'

export function CreateTemplate({ announce }: { announce: (sentence: string) => void }) {
  const create = useCreateTemplate()
  const [name, setName] = useState('')

  function submit(event: FormEvent) {
    event.preventDefault()
    if (create.isPending) return
    announce('')
    create.mutateAsync({ name }).then(
      (answer) => {
        announce(answer.created ? `${answer.name} was created.` : alreadyExists(answer.name))
        if (answer.created) setName('')
      },
      () => {},
    )
  }

  return (
    <section aria-labelledby="create-template" className={boxStyle}>
      <h2 id="create-template" className="mt-0 mb-14">
        Create a template
      </h2>
      <form className="flex flex-wrap items-center justify-between gap-9" onSubmit={submit}>
        <TextField label="Name" placeholder="Template name" value={name} onChange={(e) => setName(e.target.value)} />
        <Button type="submit">Create</Button>
      </form>
      <Refusal error={create.error} />
    </section>
  )
}
