import { Text } from '../../ui/Text.tsx'

export function UnknownType({ type }: { type: string }) {
  return (
    <div className="inset-panel py-3">
      <Text as="p" kind="support">
        This app cannot draw a “{type}” panel. Reload the page to get the latest version.
      </Text>
    </div>
  )
}
