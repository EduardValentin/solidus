import { useEffect, useId, useRef, useState, type FormEvent } from 'react'

import { useUpdateTemplate, type TemplateSummary } from '../../api/templates.ts'
import { Refusal } from '../../features/runs/Refusal.tsx'
import { boxStyle } from '../../ui/boxStyle.ts'
import { Button } from '../../ui/Button.tsx'
import { TextField } from '../../ui/TextField.tsx'
import { counted } from '../../ui/format.ts'
import { VisuallyHidden } from '../../ui/VisuallyHidden.tsx'

const SERVICE_TEMPLATE = 'Standard'

type Props = {
  template: TemplateSummary
  announce: (sentence: string) => void
  onCopy: () => void
  onDelete: () => void
}

export function TemplateSection({ template, announce, onCopy, onDelete }: Props) {
  const { id, name, is_default: isDefault, panels, companies } = template
  const update = useUpdateTemplate()
  const [text, setText] = useState(name)
  const heading = useRef<HTMLHeadingElement>(null)
  const madeDefault = useRef(false)
  const headingId = useId()

  // The pressed button leaves with the mark, so the focus goes to the section's heading.
  useEffect(() => {
    if (!isDefault || !madeDefault.current) return
    madeDefault.current = false
    heading.current?.focus()
  }, [isDefault])

  function rename(event: FormEvent) {
    event.preventDefault()
    if (update.isPending) return
    announce('')
    update.mutateAsync({ id, name: text }).then(
      (answer) => {
        setText(answer.name)
        if (answer.name !== name) announce(`${name} was renamed to ${answer.name}.`)
      },
      () => {},
    )
  }

  function makeDefault() {
    if (update.isPending) return
    announce('')
    madeDefault.current = true
    update.mutateAsync({ id, is_default: true }).then(
      () => announce(`${name} is now the default.`),
      () => {
        madeDefault.current = false
      },
    )
  }

  return (
    <section aria-labelledby={headingId} className={boxStyle}>
      <h2 ref={heading} id={headingId} tabIndex={-1} className="mt-0 mb-14 focus:outline-none">
        {name}
        {isDefault && ' · Default'}
      </h2>
      {name !== SERVICE_TEMPLATE && (
        <form className="mb-9 flex flex-wrap items-center justify-between gap-9" onSubmit={rename}>
          <TextField label="Name" value={text} onChange={(event) => setText(event.target.value)} />
          <Button type="submit">
            Rename <VisuallyHidden>{name}</VisuallyHidden>
          </Button>
        </form>
      )}
      <p className="mb-9 text-size-note text-muted">
        {counted(panels, 'panel', 'panels')} · {counted(companies, 'company', 'companies')}
      </p>
      <div className="flex flex-wrap items-center justify-between gap-9">
        {isDefault ? (
          <span className="text-size-note text-muted">Used for new companies</span>
        ) : (
          <Button aria-label={`Make ${name} the default`} onClick={makeDefault}>
            Make default
          </Button>
        )}
        <div className="flex flex-wrap gap-9">
          <Button onClick={onCopy}>
            Copy <VisuallyHidden>{name}</VisuallyHidden>
          </Button>
          {!isDefault && name !== SERVICE_TEMPLATE && (
            <Button onClick={onDelete}>
              Delete <VisuallyHidden>{name}</VisuallyHidden>
            </Button>
          )}
        </div>
      </div>
      <Refusal error={update.error} />
    </section>
  )
}
