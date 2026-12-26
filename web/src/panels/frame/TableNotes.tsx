import { Disclosure } from '../../ui/Disclosure.tsx'

export function TableNotes({ notes }: { notes: string[] }) {
  if (!notes.length) return null
  return (
    <div className="inset-panel">
      <Disclosure title="Notes">
        <ul className="grid gap-2 text-caption">
          {notes.map((note) => (
            <li key={note}>{note}</li>
          ))}
        </ul>
      </Disclosure>
    </div>
  )
}
