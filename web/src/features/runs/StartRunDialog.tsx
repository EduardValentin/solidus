import type { ComponentProps } from 'react'

import { useRunKinds, useStartRun, type Run } from '../../api/runs.ts'
import { BudgetDialog } from './BudgetDialog.tsx'

type Props = {
  title: string
  sentence: string
  kind: string
  company: string
  request: object
  onStarted: (run: Run) => void
  onClose: () => void
  finalFocus?: ComponentProps<typeof BudgetDialog>['finalFocus']
}

/** Confirms the start of a run of any kind and its budget. The caller mounts it, and unmounts it once started. */
export function StartRunDialog({ title, sentence, kind, company, request, onStarted, onClose, finalFocus }: Props) {
  const kinds = useRunKinds()
  const start = useStartRun()

  return (
    <BudgetDialog
      title={title}
      sentence={sentence}
      label="Budget, in estimated dollars"
      action="Start"
      initial={kinds.data?.kinds.find((each) => each.kind === kind)?.default_budget_usd}
      limit={kinds.data?.budget_limit_usd}
      pending={start.isPending}
      refusal={start.error ?? kinds.error}
      onConfirm={(budget_usd) => start.mutate({ kind, company, request, budget_usd }, { onSuccess: (run) => onStarted(run) })}
      onClose={onClose}
      finalFocus={finalFocus}
    />
  )
}
