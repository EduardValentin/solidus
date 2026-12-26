import { ApiError } from '../../api/client.ts'
import { Notice } from '../../ui/Notice.tsx'

/** What the service refused: its message and every reason, each said once when the message only joins them. */
export function Refusal({ error }: { error: Error | null }) {
  if (!error) return null
  const reasons = error instanceof ApiError ? error.reasons : []
  const onlyJoins = reasons.length > 0 && error.message === reasons.join('; ')

  return (
    <Notice role="alert" tone="concern">
      {!onlyJoins && <p>{error.message}</p>}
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
