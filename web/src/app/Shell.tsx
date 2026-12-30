import { Search } from 'lucide-react'
import { useRef, useState } from 'react'
import { Outlet, useLocation, useMatch } from 'react-router'

import { useActiveRuns } from '../api/runs.ts'
import { SearchDialog } from '../features/company/SearchDialog.tsx'
import { Masthead, MastheadAction, MastheadSlot, MobileMenu, useMobileMenu } from '../ui/Masthead.tsx'

export function Shell() {
  const menu = useMobileMenu()
  const trigger = useRef<HTMLButtonElement>(null)
  const [finding, setFinding] = useState(false)
  const main = useRef<HTMLElement>(null)
  const [host, setHost] = useState<HTMLDivElement | null>(null)
  const { pathname } = useLocation()
  const active = useActiveRuns().data?.length
  const company = useMatch('/companies/:ticker/*')?.params.ticker?.toUpperCase()
  return (
    <MobileMenu value={menu}>
      <Masthead
        onSkip={() => main.current?.focus()}
        destinations={[
          { label: 'Companies', to: '/', current: pathname === '/' || !!company },
          { label: 'Projections', to: '/projections', current: pathname === '/projections' },
          { label: 'Runs', to: '/runs', current: pathname === '/runs' || pathname === '/usage', activity: active },
        ]}
      >
        <div ref={setHost}>
          {!company && pathname !== '/' && (
            <MastheadAction label="Search companies" icon={Search} ref={trigger} onClick={() => setFinding(true)} />
          )}
        </div>
      </Masthead>
      {finding && <SearchDialog trigger={trigger} onClose={() => setFinding(false)} />}
      <main id="main" ref={main} tabIndex={-1}>
        <MastheadSlot.Provider value={host}>
          <Outlet />
        </MastheadSlot.Provider>
      </main>
    </MobileMenu>
  )
}
