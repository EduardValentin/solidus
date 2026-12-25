export function UnknownType({ type }: { type: string }) {
  return (
    <p className="my-12 text-size-note text-muted">
      This app cannot draw a “{type}” panel. Reload the page to get the latest version.
    </p>
  )
}
