import { ButtonLink } from '../../ui/Button.tsx'
import { Page } from '../../ui/Page.tsx'

export function NotFoundPage() {
  return (
    <Page title="Page not found" layout="reading">
      <p className="text-body text-secondary">There is no page at this address.</p>
      <div>
        <ButtonLink to="/">Companies</ButtonLink>
      </div>
    </Page>
  )
}
