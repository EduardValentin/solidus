// The rows are laid out as blocks, which can drop a table's own roles, so they are spelled out.
/* eslint-disable jsx-a11y-x/no-redundant-roles */
import { useState } from 'react'

import type { CompanyEntry } from '../../api/companies.ts'
import type { ProjectionList } from '../../api/projections.ts'
import { boxStyle } from '../../ui/boxStyle.ts'
import { Notice } from '../../ui/Notice.tsx'
import { VisuallyHidden } from '../../ui/VisuallyHidden.tsx'
import { CompanyRow } from './CompanyRow.tsx'
import { Filters, matches, NO_FILTER } from './Filters.tsx'

type Props = { companies: CompanyEntry[]; projections?: ProjectionList['projections'] }

export function CompanyTable({ companies, projections = [] }: Props) {
  const [filter, setFilter] = useState(NO_FILTER)
  const shown = companies.filter((company) => matches(company, filter))
  const projected = new Map(projections.map((each) => [each.company, each]))

  return (
    <>
      <Filters filter={filter} onChange={setFilter} />
      <VisuallyHidden>
        <span role="status">{shown.length === 1 ? '1 company' : `${shown.length} companies`}</span>
      </VisuallyHidden>
      <div className={boxStyle}>
        {shown.length === 0 ? (
          <Notice className="my-0">No company matches these filters.</Notice>
        ) : (
          <table role="table" className="block w-full">
            <caption className="mb-14 block text-left text-size-note font-label text-muted">
              Favourites first<span aria-hidden="true"> · Revenue</span>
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
                <CompanyRow key={company.ticker} company={company} projection={projected.get(company.ticker)} />
              ))}
            </tbody>
          </table>
        )}
      </div>
    </>
  )
}
