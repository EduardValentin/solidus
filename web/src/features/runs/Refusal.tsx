import { ApiError } from '../../api/client.ts'
import { Notice } from '../../ui/Notice.tsx'

/** What the service refused: its message and every reason. */
export function Refusal({ error }: { error: Error | null }) {
  if (!error) return null
  const reasons = error instanceof ApiError ? error.reasons : []

  return (
    <Notice role="alert" tone="concern">
      <p>{error.message}</p>
      {reasons.length > 0 && (
        <ul className="list-disc pl-20">
          {reasons.map((reason, place) => (
            <li key={place}>{reason}</li>
          ))}
        </ul>
      )}
    </Notice>
  )
}
