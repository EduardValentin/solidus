import { Copy, Ellipsis, Pencil, Star, Trash2 } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'

import { useUpdateTemplate, type TemplateSummary } from '../../api/templates.ts'
import { Refusal } from '../../features/runs/Refusal.tsx'
import { Button, IconButton } from '../../ui/Button.tsx'
import { counted } from '../../ui/format.ts'
import { ListRow } from '../../ui/ListRow.tsx'
import { Menu, type MenuItem } from '../../ui/Menu.tsx'
import { useMediaQuery } from '../../ui/useMediaQuery.ts'

const SERVICE_TEMPLATE = 'Standard'

type Props = {
  template: TemplateSummary
  announce: (sentence: string) => void
  onCopy: () => void
  onRename: () => void
  onDelete: () => void
}

export function TemplateRow({ template, announce, onCopy, onRename, onDelete }: Props) {
  const { id, name, is_default: isDefault, panels, companies } = template
  const update = useUpdateTemplate()
  const phone = useMediaQuery('(max-width: 760px)')
  const title = useRef<HTMLSpanElement>(null)
  const [madeDefault, setMadeDefault] = useState(false)

  // The chosen menu row leaves with the mark, so the focus goes to the template's name.
  useEffect(() => {
    if (isDefault && madeDefault) title.current?.focus()
  }, [isDefault, madeDefault])

  function makeDefault() {
    if (update.isPending) return
    announce('')
    setMadeDefault(true)
    update.mutateAsync({ id, is_default: true }).then(
      () => announce(`${name} is now the default.`),
      () => setMadeDefault(false),
    )
  }

  const items: MenuItem[] = [
    ...(phone ? [{ label: 'Copy', icon: Copy, onSelect: onCopy }] : []),
    ...(name === SERVICE_TEMPLATE ? [] : [{ label: 'Rename', icon: Pencil, onSelect: onRename }]),
    ...(isDefault ? [] : [{ label: 'Make default', icon: Star, onSelect: makeDefault }]),
    ...(isDefault || name === SERVICE_TEMPLATE
      ? []
      : [{ label: 'Delete', icon: Trash2, onSelect: onDelete, destructive: true, divider: true }]),
  ]

  return (
      <ListRow
        note={update.error && <Refusal error={update.error} />}
        title={(
            <span ref={title} tabIndex={-1}>
              {name}
            </span>
          )}
        detail={[
          isDefault && 'Default',
          counted(panels, 'panel', 'panels'),
          counted(companies, 'company', 'companies'),
        ]
          .filter(Boolean)
          .join(' · ')}
        trailing={
          <div className="flex items-center gap-1">
            {!phone && (
              <Button icon={Copy} aria-label={`Copy ${name}`} onClick={onCopy}>
                Copy
              </Button>
            )}
            {items.length > 0 && (
              <Menu title={name} items={items} trigger={<IconButton icon={Ellipsis} label={`Actions for ${name}`} />} />
            )}
          </div>
        }
      />
  )
}
