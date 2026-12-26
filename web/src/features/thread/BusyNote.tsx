export function BusyNote({ id }: { id: string }) {
  return (
    <p id={id} className="min-w-0 flex-1 text-caption text-secondary">
      A reply is in progress. Your draft will stay here.
    </p>
  )
}
