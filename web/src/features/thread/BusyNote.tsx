import { Text } from '../../ui/Text.tsx'

/** Why sending is off. The composer shows it once; the other send buttons only have it read. */
export function BusyNote({ id, unseen }: { id: string; unseen?: boolean }) {
  return (
    <div id={id} className={unseen ? 'sr-only' : 'min-w-0 flex-1'}>
      <Text kind="note" as="p">
        A reply is in progress. Your draft will stay here.
      </Text>
    </div>
  )
}
