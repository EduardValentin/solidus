import type { Run } from '../../api/runs.ts'
import { useRunAsk } from '../runs/useRunAsk.tsx'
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
  const { ask, dialog } = useRunAsk(onStarted)

  return (
    <>
      <RequestButton
        ticker={ticker}
        label={label}
        plain={plain}
        onClick={() => ask({ title: label, sentence, kind, company: ticker, request })}
      />
      {dialog}
    </>
  )
}
