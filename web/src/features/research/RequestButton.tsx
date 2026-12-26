import { useId } from 'react'

import { Button } from '../../ui/Button.tsx'
import { useResearchWork } from './useResearchWork.ts'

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
  const { working, unavailable } = useResearchWork(ticker)
  const reasonId = useId()

  return (
    <div className="flex flex-col items-start gap-1">
      <Button
        variant={plain ? 'plain' : 'secondary'}
        aria-disabled={unavailable}
        aria-describedby={working ? reasonId : undefined}
        onClick={() => !unavailable && onClick()}
      >
        {label}
      </Button>
      {/* A panel's title row holds its height, and the run's own view says the same in sight. */}
      {working && (
        <p id={reasonId} className={plain ? 'sr-only' : 'text-caption text-quiet'}>
          A run is working for this company
        </p>
      )}
    </div>
  )
}
