import type { CaseName } from '../../api/projections.ts'
import { CASES } from '../../features/projection/cases.ts'
import { Field, Select } from '../../ui/Field.tsx'
import { FilterBar } from '../../ui/FilterBar.tsx'
import { statuses } from '../../ui/Status.tsx'

export const TRACKING = ['ahead', 'on_track', 'behind', 'no_data'] as const

export type Filter = { text: string; shown: CaseName; status: string; least: string }

type Props = { filter: Filter; onChange: (filter: Filter) => void }

/** The company and case are always at hand; on a phone the rest waits behind one button. */
export function ProjectionFilterBar({ filter, onChange }: Props) {
  const change = (changes: Partial<Filter>) => onChange({ ...filter, ...changes })

  return (
    <FilterBar
      title="Filter projections"
      value={filter}
      reset={{ ...filter, status: '', least: '' }}
      filtered={filter.status !== '' || filter.least !== ''}
      onChange={onChange}
      fields={(next, edit, inline) => <Narrowing filter={next} onChange={edit} inline={inline} />}
    >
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
    </FilterBar>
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
