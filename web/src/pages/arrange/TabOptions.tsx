import type { Layout } from '../../api/panels.ts'

export function TabOptions({ tabs }: { tabs: Layout['tabs'] }) {
  return tabs.map(({ key, label }) => (
    <option key={key} value={key}>
      {label}
    </option>
  ))
}
