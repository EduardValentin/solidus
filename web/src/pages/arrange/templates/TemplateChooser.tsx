import { useState } from 'react'

import type { Layout } from '../../../api/panels.ts'
import type { Template, TemplateSummary } from '../../../api/templates.ts'
import { Select } from '../../../ui/Select.tsx'
import { changedByCompany } from './changedByCompany.ts'
import { ConfirmDialog } from './ConfirmDialog.tsx'

type Named = Pick<TemplateSummary, 'id' | 'name'>

type Props = {
  layout: Layout
  templates: TemplateSummary[]
  /** The company's template as it is arranged itself; until it is read, the page counts as changed. */
  arrangement?: Template
  unsaved: boolean
  /** The template being chosen, until the service has answered. */
  choosing?: number
  onChoose: (id: number) => void
}

export function TemplateChooser({ layout, templates, arrangement, unsaved, choosing, onChoose }: Props) {
  const { company, template: current } = layout
  const [asked, setAsked] = useState<Named>()
  const options: Named[] = templates.some(({ id }) => id === current.id) ? templates : [current, ...templates]

  const lost = [
    ...(!arrangement || changedByCompany(layout, arrangement)
      ? [`What ${company} changed in ${current.name}’s order, tabs, levels, titles and hidden panels is dropped.`]
      : []),
    ...(unsaved ? ['The unsaved changes on this page are discarded.'] : []),
  ]

  function choose(id: number) {
    if (choosing !== undefined) return
    if (lost.length > 0) setAsked(options.find((each) => each.id === id))
    else onChoose(id)
  }

  function close(confirmed: boolean) {
    setAsked(undefined)
    if (confirmed) onChoose(asked!.id)
  }

  return (
    <>
      <Select label="Template" value={choosing ?? current.id} onChange={(event) => choose(Number(event.target.value))}>
        {options.map(({ id, name }) => (
          <option key={id} value={id}>
            {name}
          </option>
        ))}
      </Select>
      {asked && (
        <ConfirmDialog
          title={`Use ${asked.name} for ${company}?`}
          sentences={lost}
          action={`Use ${asked.name}`}
          onClose={close}
        />
      )}
    </>
  )
}
