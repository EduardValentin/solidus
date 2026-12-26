import type { FigureExplanation } from '../../api/explanations.ts'
import { EntryParts } from './EntryParts.tsx'
import { HistoryPlace } from './HistoryPlace.tsx'
import { PeerValues } from './PeerValues.tsx'
import { WorkedFormula } from './WorkedFormula.tsx'

type Props = {
  explanation: FigureExplanation
  /** What the place around the explanation already calls it, so that the name is not printed twice. */
  named?: string
}

export function Explanation({ explanation, named }: Props) {
  const { address, label, unit, entry, formula, history, peers } = explanation
  return (
    <>
      {label.trim() !== named?.trim() && <h3 className="font-semibold">{label}</h3>}
      {entry && <EntryParts entry={entry} />}
      {formula && (
        <WorkedFormula ticker={address.company} periodType={address.period_type} unit={unit} formula={formula} />
      )}
      {history && <HistoryPlace ticker={address.company} unit={unit} history={history} />}
      {peers.length > 0 && <PeerValues unit={unit} peers={peers} />}
    </>
  )
}
