import { useState } from 'react'

import { useRequestLoad, type SearchMatch } from '../../api/companies.ts'
import type { Load } from './LoadProgress.tsx'

/** The loads asked for on this page, so their progress and failures outlive the dialog that asked. */
export function useLoads() {
  const requestLoad = useRequestLoad()
  const [loads, setLoads] = useState<Record<string, Load>>({})

  function load(match: SearchMatch) {
    const keep = (next: Load) => setLoads((current) => ({ ...current, [match.ticker]: next }))
    keep({ match })
    requestLoad.mutateAsync(match.ticker).then(
      (job) => keep({ match, jobId: job.id }),
      (error: Error) => keep({ match, error }),
    )
  }

  return { loads, load }
}

export type Loads = ReturnType<typeof useLoads>
