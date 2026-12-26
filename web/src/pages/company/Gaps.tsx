import { useState } from 'react'

import type { CompanyStatus } from '../../api/companies.ts'
import type { Run } from '../../api/runs.ts'
import { Button } from '../../ui/Button.tsx'
import { Dialog } from '../../ui/Dialog.tsx'
import { CloseGapsAction } from './CloseGapsAction.tsx'

type Props = { company: CompanyStatus; onStarted: (run: Run) => void }

/** How many of the company's figures have a gap; it opens the whole list, from which the gaps are closed. */
export function Gaps({ company, onStarted }: Props) {
  const [open, setOpen] = useState(false)
  const found = company.gaps ? company.gaps.line_items.length + company.gaps.breakdowns.length : 0
  if (found === 0) return null
  const count = `${found} data gap${found === 1 ? '' : 's'}`

  return (
    <>
      <Button
        variant="plain"
        className="border border-edge bg-caution px-14 text-size-control text-watch max-tablet:px-8 max-tablet:text-size-note"
        aria-haspopup="dialog" onClick={() => setOpen(true)}>
        <span aria-hidden="true">△</span>
        {count}
      </Button>
      {open && (
        <Dialog open title={count} onClose={() => setOpen(false)}>
          <ul className="m-0 list-none p-0 text-size-note text-muted">
            {company.gaps!.sentences?.map((sentence) => (
              <li key={sentence} className="my-8">
                {sentence}
              </li>
            ))}
          </ul>
          <CloseGapsAction
            company={company}
            onStarted={(run) => {
              setOpen(false)
              onStarted(run)
            }}
          />
        </Dialog>
      )}
    </>
  )
}
