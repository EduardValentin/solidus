import { useRef, useState } from 'react'
import { Link, useSearchParams } from 'react-router'

import { useLayoutTemplates, type TemplateSummary } from '../../api/templates.ts'
import { PageHeading } from '../../app/PageHeading.tsx'
import { Button } from '../../ui/Button.tsx'
import { linkButtonStyle } from '../../ui/linkButtonStyle.ts'
import { Notice } from '../../ui/Notice.tsx'
import { Spinner } from '../../ui/Spinner.tsx'
import { CopyTemplateDialog } from './CopyTemplateDialog.tsx'
import { CreateTemplate } from './CreateTemplate.tsx'
import { DeleteTemplateDialog } from './DeleteTemplateDialog.tsx'
import { TemplateSection } from './TemplateSection.tsx'

type Asked = { action: 'copy' | 'delete'; template: TemplateSummary }

export function LayoutTemplatesPage() {
  // The Arrange page that links here names its company, so the page can link back.
  const company = useSearchParams()[0].get('company')?.toUpperCase()
  const { data, error, refetch } = useLayoutTemplates()
  const [announced, setAnnounced] = useState('')
  const [asked, setAsked] = useState<Asked>()
  const list = useRef<HTMLDivElement>(null)
  const defaultName = data?.templates.find((each) => each.is_default)?.name ?? 'Standard'

  function closeDelete(deleted: boolean) {
    setAsked(undefined)
    // The button that opened the dialog goes with the template's section.
    if (deleted) list.current?.focus()
  }

  return (
    <div className="mx-auto max-w-reading">
      <PageHeading
        title="Layout templates"
        action={
          <Link to={company ? `/companies/${encodeURIComponent(company)}/arrange` : '/'} className={linkButtonStyle}>
            {company ? `Arrange ${company}` : 'Companies'}
          </Link>
        }
      />
      <Notice role="status">{announced}</Notice>
      <CreateTemplate announce={setAnnounced} />
      <div ref={list} role="group" aria-label="Templates" tabIndex={-1} className="focus:outline-none">
        {data?.templates.map((template) => (
          <TemplateSection
            key={template.id}
            template={template}
            announce={setAnnounced}
            onCopy={() => setAsked({ action: 'copy', template })}
            onDelete={() => setAsked({ action: 'delete', template })}
          />
        ))}
      </div>
      {data && data.more > 0 && (
        <Notice>{data.more === 1 ? '1 more template is not shown.' : `${data.more} more templates are not shown.`}</Notice>
      )}
      {error ? (
        <Notice role="alert" tone="concern">
          <p className="mb-8">The templates could not be read: {error.message}</p>
          <Button onClick={() => refetch()}>Try again</Button>
        </Notice>
      ) : (
        !data && (
          <Notice>
            <Spinner label="Loading templates" />
          </Notice>
        )
      )}
      {asked?.action === 'copy' && (
        <CopyTemplateDialog source={asked.template} announce={setAnnounced} onClose={() => setAsked(undefined)} />
      )}
      {asked?.action === 'delete' && (
        <DeleteTemplateDialog
          template={asked.template}
          defaultName={defaultName}
          announce={setAnnounced}
          onClose={closeDelete}
        />
      )}
    </div>
  )
}
