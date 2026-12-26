import { Notice } from './Notice.tsx'

/** What the service refused: its message and every reason, each said once when the message only joins them. */
export function Refusal({ error, lead }: { error: (Error & { reasons?: readonly string[] }) | null; lead?: string }) {
  if (!error) return null
  const reasons = error.reasons ?? []
  const onlyJoins = reasons.length > 0 && error.message === reasons.join('; ')

  return (
    <Notice role="alert" tone="loss">
      {lead && <p>{lead}</p>}
      {!onlyJoins && (!lead || !reasons.length) && <p>{error.message}</p>}
      {reasons.length > 0 && (
        <ul className="list-disc pl-5">
          {reasons.map((reason, place) => (
            <li key={place}>{reason}</li>
          ))}
        </ul>
      )}
    </Notice>
  )
}
