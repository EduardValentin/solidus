import { useQueryClient } from '@tanstack/react-query'

import { verdictKey, type Projection } from '../../api/projections.ts'
import { CompanyRunAction } from './CompanyRunAction.tsx'

type Props = { ticker: string; state: Projection['state'] }

/** Has the verdict written, which the service refuses until the projection is settled. */
export function VerdictAction({ ticker, state }: Props) {
  const client = useQueryClient()

  return (
    <CompanyRunAction
      ticker={ticker}
      kind="verdict"
      label="Get the verdict"
      blocked={state === 'settled' ? undefined : 'Settle the projection first'}
      title="Get the verdict"
      sentence={`An agent answers the ten questions for ${ticker} from its research and its settled projection.`}
      onEnded={() => {
        client.invalidateQueries({ queryKey: verdictKey(ticker) })
        client.invalidateQueries({ queryKey: ['research', ticker] })
      }}
    />
  )
}
