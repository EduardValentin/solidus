/** The footnotes the service sends with a table. */
export function TableNotes({ notes }: { notes: string[] }) {
  if (notes.length === 0) return null

  return (
    <ul className="my-12 list-none p-0 text-size-caption text-muted">
      {notes.map((note) => (
        <li key={note} className="mt-4">
          {note}
        </li>
      ))}
    </ul>
  )
}
