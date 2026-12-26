import { Plus } from 'lucide-react'
import { useState, type ReactNode, type RefObject } from 'react'

import { useCompanySearch, type SearchMatch } from '../../api/companies.ts'
import { Button } from '../../ui/Button.tsx'
import { Field } from '../../ui/Field.tsx'
import { ListRow, RecordList } from '../../ui/ListRow.tsx'
import { ReadFailure } from '../../ui/ReadState.tsx'
import { State } from '../../ui/State.tsx'
import { useDebounced } from '../../ui/useDebounced.ts'
import { VisuallyHidden } from '../../ui/VisuallyHidden.tsx'

type Result = { match: SearchMatch; action?: ReactNode; note?: ReactNode }
type Props = {
  input: RefObject<HTMLInputElement | null>
  label: string
  placeholder: string
  addLabel: string
  onAdd: (match: SearchMatch, clear: () => void) => void
  results: (matches: SearchMatch[]) => Result[]
}

export function CompanySearch({ input, label, placeholder, addLabel, onAdd, results }: Props) {
  const [text, setText] = useState('')
  const query = useDebounced(text.trim(), 300)
  const search = useCompanySearch(query)
  const rows = results(text.trim() ? (search.data ?? []) : [])
  return (
    <div className={query ? 'grid min-h-80 content-start gap-2' : 'grid content-start gap-2'}>
      <Field
        ref={input}
        type="search"
        label={label}
        hideLabel
        placeholder={placeholder}
        value={text}
        onChange={(event) => setText(event.target.value)}
      />
      {search.isLoading && <State kind="loading">Searching</State>}
      {search.error && (
        <ReadFailure
          error={search.error}
          // The button leaves with the failure, so the focus goes to the field first.
          onRetry={() => {
            input.current?.focus()
            void search.refetch()
          }}
          retained={rows.length > 0}
        />
      )}
      {search.data?.length === 0 && <State kind="unmatched">No company at the SEC matches “{query}”.</State>}
      {rows.length > 0 && (
        <RecordList frame="plain">
          {rows.map(({ match, action, note }) => (
            <ListRow
              key={match.ticker}
              title={match.ticker}
              detail={match.name}
              note={note}
              trailing={
                action ?? (
                  <Button
                    variant="plain"
                    icon={Plus}
                    onClick={() => {
                      input.current?.focus()
                      onAdd(match, () => setText(''))
                    }}
                  >
                    {addLabel} <VisuallyHidden>{match.name}</VisuallyHidden>
                  </Button>
                )
              }
            />
          ))}
        </RecordList>
      )}
    </div>
  )
}
