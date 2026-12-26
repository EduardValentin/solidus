import type { Run } from '../../api/runs.ts'
import { RunRequest } from './RunRequest.tsx'

const SENTENCE =
  'Writes every section and the nine standard judgments. It uses the linked peers, or picks three or four from the annual report when none is linked.'

type Props = { ticker: string; researched: boolean; onStarted?: (run: Run) => void }

export function ResearchAction({ ticker, researched, onStarted }: Props) {
  return (
    <RunRequest
      ticker={ticker}
      label={researched ? 'Research again' : 'Research this company'}
      sentence={SENTENCE}
      kind="research"
      request={{}}
      onStarted={onStarted}
    />
  )
}
