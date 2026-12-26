import type { Run } from '../../api/runs.ts'
import { judgeSentence } from './judgeSentence.ts'
import { RunRequest } from './RunRequest.tsx'

type Props = {
  ticker: string
  /** `statement:<key>`, `line:<source>:<name>`, `panel:<id>` or `kpi:<name>`. */
  target: string
  /** What the dialog calls the target, in place of the target itself. */
  title?: string
  exists: boolean
  /** Words alone, for the title row of a panel. */
  plain?: boolean
  onStarted?: (run: Run) => void
}

export function JudgeAction({ ticker, target, title, exists, plain, onStarted }: Props) {
  return (
    <RunRequest
      ticker={ticker}
      label={exists ? 'Judge again' : 'Judge this'}
      sentence={judgeSentence(title ?? target)}
      kind="judgment"
      request={{ target }}
      plain={plain}
      onStarted={onStarted}
    />
  )
}
