import { useRef, useState } from 'react'
import { Outlet, useLocation, useMatch } from 'react-router'

import { useActiveRuns } from '../api/runs.ts'
import { Masthead } from '../ui/Masthead.tsx'
import { MastheadSlot } from '../ui/Page.tsx'
import { ToastProvider } from '../ui/Toast.tsx'

export function Shell() {
  const main = useRef<HTMLElement>(null)
  const [host, setHost] = useState<HTMLDivElement | null>(null)
  const { pathname } = useLocation()
  const active = useActiveRuns().data?.length
  const company = useMatch('/companies/:ticker/*')?.params.ticker?.toUpperCase()
  const reading = /\/(research|questions)$/.test(pathname)
  const legacyLinks = company
    ? [
        { label: company, to: '/companies/' + company, current: !reading },
        { label: 'Research', to: '/companies/' + company + '/research', current: reading },
      ]
    : []

  return (
    <ToastProvider>
      <Masthead
        onSkip={() => main.current?.focus()}
        destinations={[
          { label: 'Companies', to: '/', current: pathname === '/' || !!company },
          ...legacyLinks,
          { label: 'Projections', to: '/projections', current: pathname === '/projections' },
          { label: 'Runs', to: '/runs', current: pathname === '/runs' || pathname === '/usage', activity: active },
        ]}
      >
        <div ref={setHost} />
      </Masthead>
      <main id="main" ref={main} tabIndex={-1}>
        <MastheadSlot.Provider value={host}>
          <Outlet />
        </MastheadSlot.Provider>
      </main>
    </ToastProvider>
  )
}
