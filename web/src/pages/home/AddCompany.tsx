import { cx } from 'class-variance-authority'
import { Plus } from 'lucide-react'
import { useRef, useState } from 'react'

import { useCompanySearch, type SearchMatch } from '../../api/companies.ts'
import { Button, ButtonLink } from '../../ui/Button.tsx'
import { Dialog } from '../../ui/Dialog.tsx'
import { Field } from '../../ui/Field.tsx'
import { ListRow, RecordList } from '../../ui/ListRow.tsx'
import { Notice } from '../../ui/Notice.tsx'
import { State } from '../../ui/State.tsx'
import { useDebounced } from '../../ui/useDebounced.ts'
import { VisuallyHidden } from '../../ui/VisuallyHidden.tsx'
import { LoadProgress } from './LoadProgress.tsx'
import type { Loads } from './useLoads.ts'

const TYPING_PAUSE_MS = 300

export function AddCompany({ open, onClose, loads }: { open: boolean; onClose: () => void; loads: Loads }) {
  const input = useRef<HTMLInputElement>(null)

  return (
    <Dialog open={open} title="Add company" initialFocus={input} onClose={onClose}>
      <Search input={input} loads={loads} />
    </Dialog>
  )
}

function Search({ input, loads }: { input: React.RefObject<HTMLInputElement | null>; loads: Loads }) {
  const [text, setText] = useState('')
  const query = useDebounced(text.trim(), TYPING_PAUSE_MS)
  const search = useCompanySearch(query)

  const matches = search.data ?? []
  const elsewhere = Object.values(loads.loads).filter(
    (load) => !matches.some((match) => match.ticker === load.match.ticker),
  )
  const rows = [...matches, ...elsewhere.map((load) => load.match)]

  // The room for results opens with the first search and stays, so that the field does not move between searches.
  return (
    <div className={cx('grid content-start gap-2', query && 'min-h-80')}>
      <Field
        ref={input}
        type="search"
        label="Search SEC companies"
        hideLabel
        placeholder="Name or ticker"
        value={text}
        onChange={(event) => setText(event.target.value)}
      />
      {search.isLoading && <State kind="loading">Searching</State>}
      {search.isError && <Notice tone="concern">The search failed: {search.error.message}</Notice>}
      {search.data?.length === 0 && <State kind="unmatched">No company at the SEC matches “{query}”.</State>}
      {rows.length > 0 && (
        <RecordList frame="plain">
          {rows.map((match) => (
            <Match key={match.ticker} match={match} loads={loads} />
          ))}
        </RecordList>
      )}
    </div>
  )
}

function Match({ match, loads }: { match: SearchMatch; loads: Loads }) {
  const load = loads.loads[match.ticker]

  return (
    <ListRow
      title={match.ticker}
      detail={match.name}
      trailing={
        !load &&
        (match.loaded ? (
          <ButtonLink variant="plain" to={`/companies/${match.ticker}`}>
            Open <VisuallyHidden>{match.name}</VisuallyHidden>
          </ButtonLink>
        ) : (
          <Button variant="plain" icon={Plus} onClick={() => loads.load(match)}>
            Add <VisuallyHidden>{match.name}</VisuallyHidden>
          </Button>
        ))
      }
      note={load && <LoadProgress load={load} onRetry={() => loads.load(match)} />}
    />
  )
}
