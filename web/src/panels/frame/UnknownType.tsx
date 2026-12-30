import { Text } from '../../ui/Text.tsx'

export function UnknownType({ type }: { type: string }) {
  return (
    <div className="inset-panel py-3">
      <Text as="p" kind="support">
        Unsupported panel “{type}”. Try reloading.
      </Text>
    </div>
  )
}
