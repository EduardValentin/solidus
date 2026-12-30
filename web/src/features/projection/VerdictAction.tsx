import { useQueryClient } from '@tanstack/react-query'

import { verdictKey, type Projection } from '../../api/projections.ts'
import { CompanyRunAction } from '../runs/CompanyRunAction.tsx'

type Props = { ticker: string; state: Projection['state'] }

/** Has the verdict written, which the service refuses until the projection is settled. */
export function VerdictAction({ ticker, state }: Props) {
  const client = useQueryClient()

  return (
    <CompanyRunAction
      ticker={ticker}
      kind="verdict"
      label="Get verdict"
      blocked={state === 'settled' ? undefined : 'Settle the projection first'}
      title="Get verdict"
      sentence={`Assess ${ticker} using its research and settled projection.`}
      onEnded={() => client.invalidateQueries({ queryKey: verdictKey(ticker) })}
    />
  )
}
