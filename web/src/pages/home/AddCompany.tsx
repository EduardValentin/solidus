import { useRef } from 'react'

import { CompanySearch } from '../../features/companies/CompanySearch.tsx'
import { ButtonLink } from '../../ui/Button.tsx'
import { Dialog } from '../../ui/Dialog.tsx'
import { VisuallyHidden } from '../../ui/VisuallyHidden.tsx'
import { LoadProgress } from './LoadProgress.tsx'
import type { Loads } from './useLoads.ts'

export function AddCompany({ open, onClose, loads }: { open: boolean; onClose: () => void; loads: Loads }) {
  const input = useRef<HTMLInputElement>(null)

  return (
    <Dialog open={open} title="Add company" initialFocus={input} onClose={onClose}>
      <CompanySearch
        input={input}
        label="Search SEC companies"
        placeholder="Name or ticker"
        addLabel="Add"
        onAdd={loads.load}
        results={(matches) => {
          const elsewhere = Object.values(loads.loads).filter(
            (load) => !matches.some((match) => match.ticker === load.match.ticker),
          )
          return [...matches, ...elsewhere.map((load) => load.match)].map((match) => {
            const load = loads.loads[match.ticker]
            return {
              match,
              action: load ? (
                false
              ) : match.loaded ? (
                <ButtonLink variant="plain" to={`/companies/${match.ticker}`}>
                  Open <VisuallyHidden>{match.name}</VisuallyHidden>
                </ButtonLink>
              ) : undefined,
              note: load && (
                <LoadProgress
                  load={load}
                  onRetry={() => {
                    input.current?.focus()
                    loads.load(match)
                  }}
                />
              ),
            }
          })
        }}
      />
    </Dialog>
  )
}
