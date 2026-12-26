import { Check } from '../../ui/Check.tsx'
import { FilterBar } from '../../ui/FilterBar.tsx'
import { Field, Select } from '../../ui/Field.tsx'
import { DEPTH_WORDS } from './depth.ts'
import { NO_FILTER, type Filter } from './filter.ts'

type Props = { filter: Filter; onChange: (filter: Filter) => void }

export function Filters({ filter, onChange }: Props) {
  return (
    <FilterBar
      title="Filter companies"
      value={filter}
      onChange={onChange}
      filtered={filter.depth !== '' || filter.attentionOnly}
      reset={{ ...NO_FILTER, text: filter.text }}
      fields={(next, change, inline) => (
        <>
          <Depth value={next.depth} onChange={(depth) => change({ ...next, depth })} hideLabel={inline} />
          <div className="medium:ml-auto">
            <Attention checked={next.attentionOnly} onChange={(attentionOnly) => change({ ...next, attentionOnly })} />
          </div>
        </>
      )}
    >
      <Field
        type="search"
        label="Name or ticker"
        hideLabel
        placeholder="Name or ticker"
        className="flex-1 medium:max-w-80"
        value={filter.text}
        onChange={(event) => onChange({ ...filter, text: event.target.value })}
      />
    </FilterBar>
  )
}

function Depth({
  value,
  onChange,
  hideLabel,
}: {
  value: Filter['depth']
  onChange: (depth: Filter['depth']) => void
  hideLabel?: boolean
}) {
  return (
    <Select
      label="Depth"
      hideLabel={hideLabel}
      value={value}
      onChange={(event) => onChange(event.target.value as Filter['depth'])}
    >
      <option value="">All depths</option>
      {Object.entries(DEPTH_WORDS).map(([depth, word]) => (
        <option key={depth} value={depth}>
          {word}
        </option>
      ))}
    </Select>
  )
}

function Attention({ checked, onChange }: { checked: boolean; onChange: (checked: boolean) => void }) {
  return <Check label="Needs attention" checked={checked} onChange={(event) => onChange(event.target.checked)} />
}
