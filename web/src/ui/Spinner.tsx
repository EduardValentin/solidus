export function Spinner({ label }: { label: string }) {
  return (
    <span role="status" className="inline-flex items-center gap-6 text-size-note text-info">
      <span aria-hidden="true">◷</span>
      {label}
    </span>
  )
}
