import { Link } from 'react-router'

import { PageHeading } from '../../app/PageHeading.tsx'

export function NotFoundPage() {
  return (
    <div className="mx-auto max-w-reading">
      <PageHeading title="Page not found" />
      <p className="mb-14">There is no page at this address.</p>
      <Link
        to="/"
        className="inline-flex items-center rounded-control font-label text-accent underline underline-offset-[0.2em] hover:bg-hover hover:text-focus"
      >
        Companies
      </Link>
    </div>
  )
}
