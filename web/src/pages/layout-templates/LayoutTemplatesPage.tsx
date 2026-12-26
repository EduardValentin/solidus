import { ArrowLeft } from 'lucide-react'
import { useRef, useState } from 'react'
import { useSearchParams } from 'react-router'

import { useLayoutTemplates, type TemplateSummary } from '../../api/templates.ts'
import { Button, ButtonLink } from '../../ui/Button.tsx'
import { Notice } from '../../ui/Notice.tsx'
import { Page } from '../../ui/Page.tsx'
import { RecordList } from '../../ui/RecordList.tsx'
import { Skeleton } from '../../ui/State.tsx'
import { CopyTemplateDialog } from './CopyTemplateDialog.tsx'
import { CreateTemplate } from './CreateTemplate.tsx'
import { DeleteTemplateDialog } from './DeleteTemplateDialog.tsx'
import { RenameTemplateDialog } from './RenameTemplateDialog.tsx'
import { TemplateRow } from './TemplateRow.tsx'

type Asked = { action: 'copy' | 'rename' | 'delete'; template: TemplateSummary }

export function LayoutTemplatesPage() {
  // The Arrange page that links here names its company, so the page can link back.
  const company = useSearchParams()[0].get('company')?.toUpperCase()
  const { data, error, refetch } = useLayoutTemplates()
  const [announced, setAnnounced] = useState('')
  const [asked, setAsked] = useState<Asked>()
  const list = useRef<HTMLUListElement>(null)
  const defaultName = data?.templates.find((each) => each.is_default)?.name ?? 'Standard'

  function closeDelete(deleted: boolean) {
    setAsked(undefined)
    // The button that opened the dialog goes with the template's row.
    if (deleted) list.current?.focus()
  }

  return (
    <Page
      layout="reading"
      title="Layout templates"
      actions={
        <>
          <ButtonLink
            variant="plain"
            icon={ArrowLeft}
            to={company ? `/companies/${encodeURIComponent(company)}/arrange` : '/'}
          >
            {company ? `Arrange ${company}` : 'Companies'}
          </ButtonLink>
          <CreateTemplate announce={setAnnounced} />
        </>
      }
    >
      <Notice role="status">{announced}</Notice>
      {data && (
        <RecordList ref={list} aria-label="Templates" tabIndex={-1}>
          {data.templates.map((template) => (
            <TemplateRow
              key={template.id}
              template={template}
              announce={setAnnounced}
              onCopy={() => setAsked({ action: 'copy', template })}
              onRename={() => setAsked({ action: 'rename', template })}
              onDelete={() => setAsked({ action: 'delete', template })}
            />
          ))}
        </RecordList>
      )}
      {data && data.more > 0 && (
        <Notice>{data.more === 1 ? '1 more template is not shown.' : `${data.more} more templates are not shown.`}</Notice>
      )}
      {error ? (
        <Notice role="alert" tone="concern" action={<Button onClick={() => refetch()}>Try again</Button>}>
          The templates could not be read: {error.message}
        </Notice>
      ) : (
        !data && <Skeleton label="Loading templates" />
      )}
      {asked?.action === 'copy' && (
        <CopyTemplateDialog source={asked.template} announce={setAnnounced} onClose={() => setAsked(undefined)} />
      )}
      {asked?.action === 'rename' && (
        <RenameTemplateDialog template={asked.template} announce={setAnnounced} onClose={() => setAsked(undefined)} />
      )}
      {asked?.action === 'delete' && (
        <DeleteTemplateDialog
          template={asked.template}
          defaultName={defaultName}
          announce={setAnnounced}
          onClose={closeDelete}
        />
      )}
    </Page>
  )
}
