import { Activity, Building2, ChartLine, Search } from 'lucide-react'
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
          { label: 'Companies', icon: Building2, to: '/', current: pathname === '/' || !!company },
          { label: 'Projections', icon: ChartLine, to: '/projections', current: pathname === '/projections' },
          { label: 'Runs', icon: Activity, to: '/runs', current: pathname === '/runs' || pathname === '/usage', activity: active },
        ]}
      >
        <div ref={setHost}>
          {!company && pathname !== '/' && (
            <MastheadAction label="Search" icon={Search} ref={trigger} onClick={() => setFinding(true)} />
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
