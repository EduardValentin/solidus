import { isCollecting, useJob, useRequestRefresh, type Job } from '../../api/companies.ts'
import { Button } from '../../ui/Button.tsx'
import { Notice } from '../../ui/Notice.tsx'

/** Asks for the company's data again. The banner shows the job's progress; a failure is said here. */
export function RefreshAction({ ticker, jobs }: { ticker: string; jobs: Job[] }) {
  const refresh = useRequestRefresh(ticker)
  const { data: asked } = useJob(refresh.data?.id ?? null)
  const busy = refresh.isPending || jobs.some(isCollecting)

  return (
    <div className="flex flex-col items-start">
      {/* Not `disabled`, which would take the focus from the button that was just pressed. */}
      <Button
        aria-disabled={busy}
        className="aria-disabled:cursor-default aria-disabled:text-muted"
        onClick={() => busy || refresh.mutate()}
      >
        Refresh
      </Button>
      {(refresh.isError || asked?.status === 'failed') && (
        <Notice role="alert" tone="concern" className="my-4">
          The refresh failed: {refresh.error?.message ?? asked?.error}
        </Notice>
      )}
    </div>
  )
}
