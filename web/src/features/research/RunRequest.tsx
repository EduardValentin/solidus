import { useState } from 'react'

import type { Run } from '../../api/runs.ts'
import { StartRunDialog } from '../runs/StartRunDialog.tsx'
import { RequestButton } from './RequestButton.tsx'

type Props = {
  ticker: string
  label: string
  sentence: string
  kind: 'research' | 'judgment'
  request: object
  plain?: boolean
  onStarted?: (run: Run) => void
}

/** A button that starts one kind of research run, once the owner has confirmed its budget. */
export function RunRequest({ ticker, label, sentence, kind, request, plain, onStarted }: Props) {
  const [asking, setAsking] = useState(false)

  return (
    <>
      <RequestButton ticker={ticker} label={label} plain={plain} onClick={() => setAsking(true)} />
      {asking && (
        <StartRunDialog
          title={label}
          sentence={sentence}
          kind={kind}
          company={ticker}
          request={request}
          onStarted={(run) => {
            setAsking(false)
            onStarted?.(run)
          }}
          onClose={() => setAsking(false)}
        />
      )}
    </>
  )
}
