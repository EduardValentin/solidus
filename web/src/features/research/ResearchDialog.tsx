import type { Run } from '../../api/runs.ts'
import { StartRunDialog } from '../runs/StartRunDialog.tsx'

const SENTENCE =
  'Writes every section and the nine standard judgments. It uses the linked peers, or picks three or four from the annual report when none is linked.'

export const researchLabel = (researched: boolean) => (researched ? 'Research again' : 'Research this company')

type Props = { ticker: string; researched: boolean; onStarted?: (run: Run) => void; onClose: () => void }

/** Confirms a research run and its budget. The caller mounts it while it is asked for. */
export function ResearchDialog({ ticker, researched, onStarted, onClose }: Props) {
  return (
    <StartRunDialog
      title={researchLabel(researched)}
      sentence={SENTENCE}
      kind="research"
      company={ticker}
      request={{}}
      onStarted={(run) => {
        onClose()
        onStarted?.(run)
      }}
      onClose={onClose}
    />
  )
}
