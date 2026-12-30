import { useQueryClient } from '@tanstack/react-query'
import type { ComponentProps } from 'react'

import { useCompany } from '../../api/companies.ts'
import { invalidateProjection } from '../../api/projections.ts'
import { CompanyRunAction } from '../runs/CompanyRunAction.tsx'

const LABELS = { first: 'Propose projection', again: 'Propose again' }

type Props = {
  ticker: string
  /** Which button is offered; neither while it is unknown whether a projection is stored. */
  offer: keyof typeof LABELS | undefined
  children?: ComponentProps<typeof CompanyRunAction>['children']
}

/** Has a projection proposed. It stays mounted while the projection is read again. */
export function ProposeAction({ ticker, offer, children }: Props) {
  const client = useQueryClient()
  const company = useCompany(ticker)

  return (
    <CompanyRunAction
      ticker={ticker}
      kind="propose_projection"
      label={offer && !company.isPending ? LABELS[offer] : undefined}
      primary={offer === 'first'}
      blocked={company.data?.proposal_refusal ?? undefined}
      title="Propose projection"
      sentence={`Build bull, base and bear cases from ${ticker} research.`}
      onEnded={() => invalidateProjection(client, ticker)}
    >
      {children}
    </CompanyRunAction>
  )
}
