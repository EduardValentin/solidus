import { ButtonLink } from '../../ui/Button.tsx'
import { Page } from '../../ui/Page.tsx'

export function NotFoundPage() {
  return (
    <Page title="Page not found" layout="reading">
      <div>
        <ButtonLink to="/">Companies</ButtonLink>
      </div>
    </Page>
  )
}
