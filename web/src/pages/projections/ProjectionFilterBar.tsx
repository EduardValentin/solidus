import { SlidersHorizontal } from 'lucide-react'
import { useState } from 'react'

import type { CaseName } from '../../api/projections.ts'
import { CASES } from '../../features/projection/cases.ts'
import { Button, IconButton } from '../../ui/Button.tsx'
import { Dialog } from '../../ui/Dialog.tsx'
import { Field, Select } from '../../ui/Field.tsx'
import type { TrackingStatusName } from '../../ui/StatusMarker.tsx'
import { statuses } from '../../ui/Status.tsx'
import { useMediaQuery } from '../../ui/useMediaQuery.ts'

export const TRACKING: TrackingStatusName[] = ['ahead', 'on_track', 'behind', 'no_data']

export type Filter = { text: string; shown: CaseName; status: string; least: string }

type Props = { filter: Filter; onChange: (filter: Filter) => void }

/** The company and case are always at hand; on a phone the rest waits behind one button. */
export function ProjectionFilterBar({ filter, onChange }: Props) {
  const phone = useMediaQuery('(max-width: 760px)')
  const change = (changes: Partial<Filter>) => onChange({ ...filter, ...changes })

  return (
    <div role="search" className="flex flex-wrap items-end gap-3">
      <Field
        type="search"
        label="Company"
        hideLabel
        placeholder="Company"
        className="flex-1 medium:max-w-80"
        value={filter.text}
        onChange={(event) => change({ text: event.target.value })}
      />
      <Select
        label="Case"
        hideLabel
        value={filter.shown}
        onChange={(event) => change({ shown: event.target.value as CaseName })}
      >
        {CASES.map((each) => (
          <option key={each.value} value={each.value}>
            {each.label} case
          </option>
        ))}
      </Select>
      {phone ? (
        <FilterSheet filter={filter} onChange={onChange} />
      ) : (
        <Narrowing filter={filter} onChange={onChange} inline />
      )}
    </div>
  )
}

function Narrowing({ filter, onChange, inline }: Props & { inline?: boolean }) {
  return (
    <>
      <Select
        label="Tracking"
        hideLabel={inline}
        value={filter.status}
        onChange={(event) => onChange({ ...filter, status: event.target.value })}
      >
        <option value="">All tracking</option>
        {TRACKING.map((status) => (
          <option key={status} value={status}>
            {statuses[status][0]}
          </option>
        ))}
      </Select>
      <Field
        label="Return at least (%)"
        hideLabel={inline}
        inputMode="decimal"
        placeholder={inline ? 'Return at least (%)' : 'Any'}
        className="medium:max-w-48"
        value={filter.least}
        onChange={(event) => onChange({ ...filter, least: event.target.value })}
      />
    </>
  )
}

function FilterSheet({ filter, onChange }: Props) {
  const [draft, setDraft] = useState<Filter>()
  const narrowed = filter.status !== '' || filter.least !== ''
  const close = () => setDraft(undefined)
  const apply = (next: Filter) => {
    onChange(next)
    close()
  }

  return (
    <>
      <IconButton
        icon={SlidersHorizontal}
        label={narrowed ? 'Filter projections, filtered' : 'Filter projections'}
        pressed={narrowed}
        aria-haspopup="dialog"
        onClick={() => setDraft(filter)}
      />
      <Dialog
        open={draft !== undefined}
        title="Filter projections"
        onClose={close}
        footer={
          <>
            <Button onClick={() => apply({ ...filter, status: '', least: '' })}>Reset</Button>
            <Button variant="primary" onClick={() => draft && apply(draft)}>
              Apply
            </Button>
          </>
        }
      >
        {draft && (
          <div className="grid gap-4">
            <Narrowing filter={draft} onChange={setDraft} />
          </div>
        )}
      </Dialog>
    </>
  )
}
