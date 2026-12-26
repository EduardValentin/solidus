import type { Panel } from '../../api/panels.ts'
import { Select } from '../../ui/Field.tsx'
import { showPanel } from './showPanel.ts'

/** A list of the tab's tables; choosing one moves to it, and the list is ready for the next choice. */
export function JumpToStatement({ panels }: { panels: Panel[] }) {
  return (
    <div className="max-w-sm">
      <Select hideLabel label="Jump to statement" value="" onChange={(event) => showPanel(Number(event.target.value))}>
        <option value="" disabled>
          Jump to statement
        </option>
        {panels.map(({ id, title }) => (
          <option key={id} value={id}>
            {title}
          </option>
        ))}
      </Select>
    </div>
  )
}
