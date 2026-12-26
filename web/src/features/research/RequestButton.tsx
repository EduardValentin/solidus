import { Scale } from 'lucide-react'
import { useId } from 'react'

import { Button } from '../../ui/Button.tsx'
import { MenuAction } from '../../ui/Menu.tsx'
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
  const request = () => !unavailable && onClick()
  const describedBy = working ? reasonId : undefined

  return (
    <div className="flex flex-col items-start gap-1">
      {plain ? (
        <MenuAction icon={Scale} label={label} unavailable={unavailable} describedBy={describedBy} onClick={request} />
      ) : (
        <Button aria-disabled={unavailable} aria-describedby={describedBy} onClick={request}>
          {label}
        </Button>
      )}
      {working && (
        <p id={reasonId} className={plain ? 'sr-only' : 'text-caption text-quiet'}>
          A run is working for this company
        </p>
      )}
    </div>
  )
}
