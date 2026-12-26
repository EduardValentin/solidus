import { useLayoutEffect, useRef, useState } from 'react'

import { isActive, useCancelRun, useContinueRun, useRunKinds, type Run } from '../../api/runs.ts'
import { Button } from '../../ui/Button.tsx'
import { dollars } from '../../ui/format.ts'
import { BudgetDialog } from './BudgetDialog.tsx'
import { Refusal } from './Refusal.tsx'

/** What the owner can do with a run: stop one that waits or works, continue one that broke off. */
export function RunActions({ run, onStopGone }: { run: Run; onStopGone?: () => void }) {
  if (isActive(run)) return <StopRun run={run} onGone={onStopGone} />
  if (run.status === 'failed' || run.status === 'budget_reached') return <ContinueRun run={run} />
  return null
}

const unavailable = 'aria-disabled:cursor-default aria-disabled:text-muted'

function StopRun({ run, onGone }: { run: Run; onGone?: () => void }) {
  const cancel = useCancelRun()
  const busy = cancel.isPending || run.cancel_requested
  const button = useRef<HTMLButtonElement>(null)

  // Tells that the button left with the focus on it, while it is still there to be asked.
  useLayoutEffect(() => {
    const element = button.current
    return () => {
      if (document.activeElement === element) onGone?.()
    }
  }, [onGone])

  return (
    <div className="my-14">
      {/* Not `disabled`, which would take the focus from the button that was just pressed. */}
      <Button ref={button} aria-disabled={busy} className={unavailable} onClick={() => busy || cancel.mutate(run.id)}>
        <span aria-hidden="true">■</span>
        {run.cancel_requested ? 'Stopping' : 'Stop run'}
      </Button>
      <Refusal error={cancel.error} />
    </div>
  )
}

function ContinueRun({ run }: { run: Run }) {
  const resume = useContinueRun()
  const [asking, setAsking] = useState(false)
  // The service refuses to continue such a run without a further amount.
  const spent = run.status === 'budget_reached' || run.estimated_usd >= run.budget_usd

  const press = () => {
    if (resume.isPending) return
    resume.reset()
    if (spent) setAsking(true)
    else resume.mutate({ runId: run.id })
  }

  return (
    <div className="my-14">
      <Button aria-disabled={resume.isPending} className={unavailable} onClick={press}>
        Continue run
      </Button>
      {asking ? (
        <FurtherBudgetDialog
          run={run}
          pending={resume.isPending}
          refusal={resume.error}
          onConfirm={(budget_usd) => resume.mutate({ runId: run.id, budget_usd })}
          onClose={() => setAsking(false)}
        />
      ) : (
        <Refusal error={resume.error} />
      )}
    </div>
  )
}

type FurtherProps = {
  run: Run
  pending: boolean
  refusal: Error | null
  onConfirm: (amount: number) => void
  onClose: () => void
}

/** The further amount a run at its budget may use: what it has used and this stay within the service's limit. */
function FurtherBudgetDialog({ run, pending, refusal, onConfirm, onClose }: FurtherProps) {
  const kinds = useRunKinds()
  const usual = kinds.data?.kinds.find((each) => each.kind === run.kind)?.default_budget_usd ?? run.budget_usd
  // Whole cents, without losing one to binary fractions.
  const limit = kinds.data && Math.floor((kinds.data.budget_limit_usd - run.estimated_usd) * 100 + 1e-6) / 100

  return (
    <BudgetDialog
      title="Continue run"
      sentence={`The run has used ${dollars(run.estimated_usd)} of its ${dollars(run.budget_usd)}. Give the further amount it may use.`}
      label="Further budget, in estimated dollars"
      action="Continue run"
      initial={limit === undefined ? undefined : Math.min(usual, limit)}
      limit={limit}
      pending={pending}
      refusal={refusal ?? kinds.error}
      onConfirm={onConfirm}
      onClose={onClose}
    />
  )
}
