export function BusyNote({ id }: { id: string }) {
  return (
    <small id={id} className="text-size-note text-muted">
      A reply is in progress. Your draft will stay here.
    </small>
  )
}
