import { useDeleteTemplate, useLayoutTemplate, type TemplateSummary } from '../../api/templates.ts'
import { ConfirmDialog } from '../../ui/ConfirmDialog.tsx'
import { ReadFailure } from '../../ui/ReadState.tsx'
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

  return (
    <ConfirmDialog
      title={`Delete ${template.name}?`}
      action="Delete the template"
      destructive
      pending={remove.isPending}
      unavailable={!detail.data}
      error={remove.error}
      onConfirm={confirm}
      onClose={() => onClose(false)}
    >
      {detail.data ? (
        <p>{returned(detail.data.companies, `the default template, ${defaultName}`)}</p>
      ) : detail.error ? (
        <ReadFailure what="Its companies" error={detail.error} onRetry={detail.refetch} retained />
      ) : (
        <Skeleton label="Reading its companies" lines={1} />
      )}
    </ConfirmDialog>
  )
}
