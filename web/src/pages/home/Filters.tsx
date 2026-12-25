import type { CompanyEntry } from '../../api/companies.ts'
import { Checkbox } from '../../ui/Checkbox.tsx'
import { Select } from '../../ui/Select.tsx'
import { TextField } from '../../ui/TextField.tsx'
import { DEPTH_WORDS } from './depth.ts'

export type Filter = { text: string; depth: keyof typeof DEPTH_WORDS | ''; attentionOnly: boolean }

export const NO_FILTER: Filter = { text: '', depth: '', attentionOnly: false }

export function matches(company: CompanyEntry, { text, depth, attentionOnly }: Filter): boolean {
  return (
    `${company.ticker} ${company.name}`.toLowerCase().includes(text.trim().toLowerCase()) &&
    (depth === '' || company.depth === depth) &&
    (!attentionOnly || company.attention.length > 0)
  )
}

export function Filters({ filter, onChange }: { filter: Filter; onChange: (filter: Filter) => void }) {
  return (
    <div className="mb-20 flex flex-wrap items-center gap-16">
      <div className="max-tablet:w-full">
        <TextField
          label="Search name or ticker"
          hideLabel
          type="search"
          placeholder="Search name or ticker"
          className="w-search max-tablet:w-full"
          value={filter.text}
          onChange={(event) => onChange({ ...filter, text: event.target.value })}
        />
      </div>
      <Select
        label="Depth"
        value={filter.depth}
        onChange={(event) => onChange({ ...filter, depth: event.target.value as Filter['depth'] })}
      >
        <option value="">All</option>
        {Object.entries(DEPTH_WORDS).map(([depth, word]) => (
          <option key={depth} value={depth}>
            {word}
          </option>
        ))}
      </Select>
      <Checkbox
        label="Needs attention"
        checked={filter.attentionOnly}
        onChange={(event) => onChange({ ...filter, attentionOnly: event.target.checked })}
      />
    </div>
  )
}
