import { useDeleteTemplate, useLayoutTemplate, type TemplateSummary } from '../../api/templates.ts'
import { ConfirmDialog } from '../../ui/ConfirmDialog.tsx'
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
    <ConfirmDialog
      title={`Delete ${template.name}?`}
      action={unread ? 'Try again' : 'Delete the template'}
      destructive={!unread}
      pending={remove.isPending}
      unavailable={!unread && !detail.data}
      error={remove.error}
      onConfirm={unread ? () => void detail.refetch() : confirm}
      onClose={() => onClose(false)}
    >
      {detail.data ? (
        <p>{returned(detail.data.companies, `the default template, ${defaultName}`)}</p>
      ) : detail.error ? (
        <p>Its companies could not be read: {detail.error.message}</p>
      ) : (
        <Skeleton label="Reading its companies" lines={1} />
      )}
    </ConfirmDialog>
  )
}
