// The rows are laid out as blocks, which can drop a table's own roles, so they are spelled out.
/* eslint-disable jsx-a11y-x/no-redundant-roles */
import { useState } from 'react'

import type { CompanyEntry } from '../../api/companies.ts'
import { Notice } from '../../ui/Notice.tsx'
import { VisuallyHidden } from '../../ui/VisuallyHidden.tsx'
import { CompanyRow } from './CompanyRow.tsx'
import { Filters, matches, NO_FILTER } from './Filters.tsx'

export function CompanyTable({ companies }: { companies: CompanyEntry[] }) {
  const [filter, setFilter] = useState(NO_FILTER)
  const shown = companies.filter((company) => matches(company, filter))

  return (
    <>
      <Filters filter={filter} onChange={setFilter} />
      <VisuallyHidden>
        <span role="status">{shown.length === 1 ? '1 company' : `${shown.length} companies`}</span>
      </VisuallyHidden>
      <div className="mb-14 min-w-0 rounded-panel border border-border bg-panel p-22 max-tablet:p-14">
        {shown.length === 0 ? (
          <Notice className="my-0">No company matches these filters.</Notice>
        ) : (
          <table role="table" className="block w-full">
            <caption className="mb-14 block text-left text-size-heading font-heading tracking-[-0.015em]">
              Favourites first
            </caption>
            <thead role="rowgroup" className="sr-only">
              <tr role="row">
                {['Favourite', 'Company', 'Revenue', 'Status'].map((heading) => (
                  <th key={heading} role="columnheader" scope="col">
                    {heading}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody role="rowgroup" className="block">
              {shown.map((company) => (
                <CompanyRow key={company.ticker} company={company} />
              ))}
            </tbody>
          </table>
        )}
      </div>
    </>
  )
}
