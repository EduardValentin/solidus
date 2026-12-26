export function UnknownType({ type }: { type: string }) {
  return (
    <p className="inset-panel py-3 text-control text-secondary">
      This app cannot draw a “{type}” panel. Reload the page to get the latest version.
    </p>
  )
}
