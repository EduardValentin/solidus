import { useRef, useState } from 'react'

import { useDeleteTemplate, useLayoutTemplate, type TemplateSummary } from '../../api/templates.ts'
import { Refusal } from '../../features/runs/Refusal.tsx'
import { Button } from '../../ui/Button.tsx'
import { Dialog } from '../../ui/Dialog.tsx'
import { Spinner } from '../../ui/Spinner.tsx'
import { returned } from './sentences.ts'

type Props = {
  template: TemplateSummary
  defaultName: string
  announce: (sentence: string) => void
  onClose: (deleted: boolean) => void
}

export function DeleteTemplateDialog({ template, defaultName, announce, onClose }: Props) {
  const detail = useLayoutTemplate(template.id)
  const remove = useDeleteTemplate()
  const [open, setOpen] = useState(true)
  const deleted = useRef(false)

  function confirm() {
    if (remove.isPending) return
    remove.mutateAsync(template.id).then(
      (answer) => {
        const companies = answer.companies_returned_to_default
        announce(
          `${template.name} was deleted. ${companies.length ? returned(companies, defaultName) : 'No company followed it.'}`,
        )
        deleted.current = true
        setOpen(false)
      },
      () => {},
    )
  }

  return (
    <Dialog open={open} title={`Delete ${template.name}?`} onClose={() => onClose(deleted.current)}>
      <p className="mb-14">
        {detail.data ? (
          returned(detail.data.companies, `the default template, ${defaultName}`)
        ) : detail.error ? (
          `Its companies could not be read: ${detail.error.message}`
        ) : (
          <Spinner label="Reading its companies" />
        )}
      </p>
      <Refusal error={remove.error} />
      {detail.error && !detail.data ? (
        <Button className="mr-9" onClick={() => detail.refetch()}>
          Try again
        </Button>
      ) : (
        <Button
          className="mr-9 aria-disabled:cursor-default aria-disabled:text-muted"
          aria-disabled={!detail.data}
          onClick={() => detail.data && confirm()}
        >
          Delete the template
        </Button>
      )}
    </Dialog>
  )
}
