import { useDeleteTemplate, useLayoutTemplate, type TemplateSummary } from '../../api/templates.ts'
import { Refusal } from '../../features/runs/Refusal.tsx'
import { Button } from '../../ui/Button.tsx'
import { Dialog } from '../../ui/Dialog.tsx'
import { Skeleton } from '../../ui/State.tsx'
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

  function confirm() {
    if (remove.isPending) return
    remove.mutateAsync(template.id).then(
      (answer) => {
        const companies = answer.companies_returned_to_default
        announce(
          `${template.name} was deleted. ${companies.length ? returned(companies, defaultName) : 'No company followed it.'}`,
        )
        onClose(true)
      },
      () => {},
    )
  }

  const unread = detail.error && !detail.data

  return (
    <Dialog
      open
      title={`Delete ${template.name}?`}
      onClose={() => onClose(false)}
      footer={
        <>
          <Button onClick={() => onClose(false)}>Cancel</Button>
          {unread ? (
            <Button variant="primary" onClick={() => detail.refetch()}>
              Try again
            </Button>
          ) : (
            <Button
              variant="destructive"
              pending={remove.isPending}
              aria-disabled={!detail.data}
              onClick={() => detail.data && confirm()}
            >
              Delete the template
            </Button>
          )}
        </>
      }
    >
      <div className="grid gap-3">
        {detail.data ? (
          <p>{returned(detail.data.companies, `the default template, ${defaultName}`)}</p>
        ) : detail.error ? (
          <p>Its companies could not be read: {detail.error.message}</p>
        ) : (
          <Skeleton label="Reading its companies" lines={1} />
        )}
        <Refusal error={remove.error} />
      </div>
    </Dialog>
  )
}
