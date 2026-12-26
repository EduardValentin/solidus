import { useId } from 'react'

import { useActiveRuns } from '../../api/runs.ts'
import { Button } from '../../ui/Button.tsx'

const RESEARCH_KINDS = ['research', 'judgment']

type Props = {
  ticker: string
  label: string
  /** Words alone, for the title row of a panel. */
  plain?: boolean
  onClick: () => void
}

/**
 * Asks for research work. While a research or judgment run of the company waits or works it stays reachable by
 * keyboard, does nothing and says why.
 */
export function RequestButton({ ticker, label, plain = false, onClick }: Props) {
  const { data: active } = useActiveRuns(ticker)
  const reasonId = useId()
  const working = active?.some((run) => RESEARCH_KINDS.includes(run.kind)) ?? false
  const disabled = working || active === undefined

  return (
    <div className="flex flex-col items-start gap-4">
      <Button
        variant={plain ? 'plain' : 'secondary'}
        className={`${plain ? 'px-4 text-size-note text-accent' : ''} aria-disabled:cursor-default aria-disabled:text-muted`}
        aria-disabled={disabled}
        aria-describedby={working ? reasonId : undefined}
        onClick={() => !disabled && onClick()}
      >
        {label}
      </Button>
      {/* A panel's title row holds its height, and the run's own view says the same in sight. */}
      {working && (
        <p id={reasonId} className={plain ? 'sr-only' : 'm-0 text-size-note text-muted'}>
          A run is working for this company
        </p>
      )}
    </div>
  )
}
