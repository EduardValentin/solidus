import { Field } from '../../ui/Field.tsx'
import { SectionHeading } from '../../ui/Panel.tsx'

export function HistoryFilter({ value, onChange }: { value: string; onChange: (value: string) => void }) {
  return (
    <div className="grid min-w-0 gap-2">
      <SectionHeading title="Question history" />
      <Field
        label="Filter"
        hideLabel
        type="search"
        placeholder="Filter questions and answers"
        value={value}
        onChange={(event) => onChange(event.target.value)}
      />
    </div>
  )
}
