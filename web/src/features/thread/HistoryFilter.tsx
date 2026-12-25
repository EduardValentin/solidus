import { TextField } from '../../ui/TextField.tsx'

export function HistoryFilter({ value, onChange }: { value: string; onChange: (value: string) => void }) {
  return (
    <div className="my-14 flex flex-wrap items-center justify-between gap-9">
      <h2>Question history</h2>
      <TextField
        label="Filter"
        type="search"
        placeholder="Search questions and answers"
        className="w-search max-w-full"
        value={value}
        onChange={(event) => onChange(event.target.value)}
      />
    </div>
  )
}
