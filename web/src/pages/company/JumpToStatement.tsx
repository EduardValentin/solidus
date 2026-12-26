import type { Panel } from '../../api/panels.ts'
import { Select } from '../../ui/Select.tsx'
import { showPanel } from './showPanel.ts'

/** A list of the tab's tables; choosing one moves to it, and the list is ready for the next choice. */
export function JumpToStatement({ panels }: { panels: Panel[] }) {
  return (
    <div className="mb-16">
      <Select label="Jump to statement" value="" onChange={(event) => showPanel(Number(event.target.value))}>
        <option value="" disabled>
          Choose a table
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
