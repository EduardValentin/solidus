import { useState } from 'react'

import { useCompanySearch, useRequestLoad, type SearchMatch } from '../../api/companies.ts'
import { boxStyle } from '../../ui/boxStyle.ts'
import { Button } from '../../ui/Button.tsx'
import { Notice } from '../../ui/Notice.tsx'
import { Spinner } from '../../ui/Spinner.tsx'
import { TextField } from '../../ui/TextField.tsx'
import { useDebounced } from '../../ui/useDebounced.ts'
import { VisuallyHidden } from '../../ui/VisuallyHidden.tsx'
import { LoadProgress, type Load } from './LoadProgress.tsx'

const TYPING_PAUSE_MS = 300

export function AddCompany() {
  const [text, setText] = useState('')
  const query = useDebounced(text.trim(), TYPING_PAUSE_MS)
  const search = useCompanySearch(query)
  const requestLoad = useRequestLoad()
  const [loads, setLoads] = useState<Record<string, Load>>({})

  const matches = search.data ?? []
  const elsewhere = Object.values(loads).filter((load) => !matches.some((match) => match.ticker === load.match.ticker))
  const rows = [...matches, ...elsewhere.map((load) => load.match)]

  function load(match: SearchMatch) {
    const keep = (next: Load) => setLoads((current) => ({ ...current, [match.ticker]: next }))
    keep({ match })
    requestLoad.mutateAsync(match.ticker).then(
      (job) => keep({ match, jobId: job.id }),
      (error: Error) => keep({ match, error }),
    )
  }

  return (
    <details className={`${boxStyle} not-open:py-0`}>
      <summary className="py-12 font-heading">Add a company</summary>
      <div className="mt-8">
        <TextField
          label="Search SEC companies"
          hideLabel
          type="search"
          placeholder="Search SEC companies"
          className="w-search max-tablet:w-full"
          value={text}
          onChange={(event) => setText(event.target.value)}
        />
      </div>
      {search.isLoading && (
        <Notice>
          <Spinner label="Searching" />
        </Notice>
      )}
      {search.isError && (
        <Notice role="alert" tone="concern">
          The search failed: {search.error.message}
        </Notice>
      )}
      {search.data?.length === 0 && <Notice role="status">No company at the SEC matches “{query}”.</Notice>}
      {rows.length > 0 && (
        <ul className="mt-14">
          {rows.map((match) => (
            <li
              key={match.ticker}
              className={`flex items-center justify-between gap-10 border-t border-border py-14 ${loads[match.ticker] ? 'flex-wrap' : ''}`}
            >
              <span className="min-w-0">
                {match.name} · {match.ticker}
              </span>
              {loads[match.ticker] ? (
                <LoadProgress load={loads[match.ticker]} onRetry={() => load(match)} />
              ) : match.loaded ? (
                <span className="flex-none text-size-note text-muted">Loaded</span>
              ) : (
                <Button className="flex-none" onClick={() => load(match)}>
                  Load <VisuallyHidden>{match.name}</VisuallyHidden>
                </Button>
              )}
            </li>
          ))}
        </ul>
      )}
    </details>
  )
}
