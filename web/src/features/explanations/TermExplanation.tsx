import { useExplanations } from '../../api/explanations.ts'
import { EntryParts } from './EntryParts.tsx'
import { ReadState } from '../../ui/ReadState.tsx'

export function TermExplanation({ entryKind, entryKey }: { entryKind: string; entryKey: string }) {
  const read = useExplanations(entryKind, true)
  return (
    <ReadState read={read}>
      {({ entries }) => {
        const entry = entries.find((each) => each.key === entryKey)
        if (!entry) return <p className="text-secondary">There is no explanation of this yet.</p>
        return (
          <>
            {entry.label && <h3 className="font-semibold">{entry.label}</h3>}
            <EntryParts entry={entry} />
          </>
        )
      }}
    </ReadState>
  )
}
