import { SlidersHorizontal } from 'lucide-react'
import { useState } from 'react'

import { Button, IconButton } from '../../ui/Button.tsx'
import { Check } from '../../ui/Check.tsx'
import { Dialog } from '../../ui/Dialog.tsx'
import { Field, Select } from '../../ui/Field.tsx'
import { useMediaQuery } from '../../ui/useMediaQuery.ts'
import { DEPTH_WORDS } from './depth.ts'
import { NO_FILTER, type Filter } from './filter.ts'

type Props = { filter: Filter; onChange: (filter: Filter) => void }

export function Filters({ filter, onChange }: Props) {
  const phone = useMediaQuery('(max-width: 760px)')

  return (
    <div role="search" className="flex flex-wrap items-center gap-3">
      <Field
        type="search"
        label="Name or ticker"
        hideLabel
        placeholder="Name or ticker"
        className="flex-1 medium:max-w-80"
        value={filter.text}
        onChange={(event) => onChange({ ...filter, text: event.target.value })}
      />
      {phone ? (
        <FilterSheet filter={filter} onChange={onChange} />
      ) : (
        <>
          <Depth value={filter.depth} onChange={(depth) => onChange({ ...filter, depth })} hideLabel />
          <div className="ml-auto">
            <Attention checked={filter.attentionOnly} onChange={(attentionOnly) => onChange({ ...filter, attentionOnly })} />
          </div>
        </>
      )}
    </div>
  )
}

function FilterSheet({ filter, onChange }: Props) {
  const [draft, setDraft] = useState<Filter>()
  const narrowed = filter.depth !== '' || filter.attentionOnly
  const close = () => setDraft(undefined)

  return (
    <>
      <IconButton
        icon={SlidersHorizontal}
        label={narrowed ? 'Filter companies, filtered' : 'Filter companies'}
        pressed={narrowed}
        aria-haspopup="dialog"
        onClick={() => setDraft(filter)}
      />
      <Dialog
        open={draft !== undefined}
        title="Filter companies"
        onClose={close}
        footer={
          <>
            <Button
              onClick={() => {
                onChange({ ...NO_FILTER, text: filter.text })
                close()
              }}
            >
              Reset
            </Button>
            <Button
              variant="primary"
              onClick={() => {
                if (draft) onChange(draft)
                close()
              }}
            >
              Apply
            </Button>
          </>
        }
      >
        {draft && (
          <div className="grid gap-4">
            <Depth value={draft.depth} onChange={(depth) => setDraft({ ...draft, depth })} />
            <Attention checked={draft.attentionOnly} onChange={(attentionOnly) => setDraft({ ...draft, attentionOnly })} />
          </div>
        )}
      </Dialog>
    </>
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
