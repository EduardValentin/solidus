import { useState } from 'react'

import { ConfirmDialog } from '../../../ui/ConfirmDialog.tsx'
import { Select } from '../../../ui/Field.tsx'

export type Scope = 'company' | 'template'

type Props = { scope: Scope; unsaved: boolean; onScope: (scope: Scope) => void }

export function ScopeSelect({ scope, unsaved, onScope }: Props) {
  const [asked, setAsked] = useState<Scope>()

  function choose(next: Scope) {
    if (unsaved) setAsked(next)
    else onScope(next)
  }

  function discard() {
    setAsked(undefined)
    onScope(asked!)
  }

  return (
    <>
      <Select label="Apply to" value={scope} onChange={(event) => choose(event.target.value as Scope)}>
        <option value="company">This company</option>
        <option value="template">The template</option>
      </Select>
      {asked && (
        <ConfirmDialog
          title="Discard the unsaved changes?"
          action="Discard the changes"
          destructive
          onConfirm={discard}
          onClose={() => setAsked(undefined)}
        >
          <p>Changing what you arrange starts again from what is saved.</p>
        </ConfirmDialog>
      )}
    </>
  )
}
