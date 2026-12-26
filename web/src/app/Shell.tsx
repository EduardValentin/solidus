import { useRef, type MouseEvent } from 'react'
import { Link, NavLink, Outlet, useHref, useLocation, useMatch } from 'react-router'

import { RunsLink } from '../features/runs/RunsLink.tsx'

const NAV_LINK =
  'flex items-center justify-center gap-4 rounded-control p-4 text-size-note font-label text-muted hover:bg-hover hover:text-focus aria-[current]:border aria-[current]:border-edge aria-[current]:bg-active aria-[current]:text-tab aria-[current]:shadow-[inset_0_calc(-1*var(--space-2))_var(--color-accent)] tablet:gap-9 tablet:p-9 tablet:text-size-control desktop:px-16'

function TabIcon({ path }: { path: string }) {
  return (
    <svg
      aria-hidden="true"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.9"
      strokeLinecap="round"
      strokeLinejoin="round"
      className="size-icon flex-none max-tablet:hidden"
    >
      <path d={path} />
    </svg>
  )
}

export function Shell() {
  const main = useRef<HTMLElement>(null)
  const { pathname, search } = useLocation()
  // The <base> tag would send a bare "#main" to the home page, so the link keeps the current address.
  const here = useHref({ pathname, search })
  const company = useMatch('/companies/:ticker/*')?.params.ticker?.toUpperCase()
  const onResearch = useMatch('/companies/:ticker/research') !== null
  const onQuestions = useMatch('/companies/:ticker/questions') !== null
  const reading = onResearch || onQuestions

  function skipToContent(event: MouseEvent) {
    event.preventDefault()
    main.current?.focus()
  }

  return (
    <>
      <header className="border-b border-border bg-header">
        <div className="mx-auto flex min-h-header max-w-content flex-col flex-wrap items-start px-12 py-4 tablet:grid tablet:grid-cols-[auto_1fr] tablet:items-center tablet:gap-8 tablet:px-20 tablet:py-0 split:grid-cols-[1fr_auto_1fr] desktop:px-32">
          <a
            href={here}
            onClick={skipToContent}
            aria-label="Solidus · Skip to content"
            className="flex items-center gap-9 justify-self-start rounded-control text-[length:var(--space-20)] font-title tracking-[-0.04em] hover:bg-hover hover:text-focus tablet:text-size-brand"
          >
            <svg viewBox="0 0 32 32" aria-hidden="true" className="block w-26 tablet:w-32">
              <path className="fill-latest-one" d="M1 17 10 2h21l-5 8H14l-4 7Z" />
              <path className="fill-brand" d="M31 15 22 30H1l5-8h12l4-7Z" />
            </svg>
            Solidus
          </a>
          <nav
            aria-label="Main"
            className="flex w-full flex-wrap items-center justify-between gap-8 tablet:w-auto tablet:flex-nowrap tablet:justify-self-center split:col-start-2"
          >
            <NavLink to="/" end className={NAV_LINK}>
              <TabIcon path="M3 21V5h10v16M13 10h8v11M7 9h2M7 13h2M7 17h2M17 14h1M17 18h1" />
              Companies
            </NavLink>
            {company && (
              <>
                <Link to={`/companies/${company}`} aria-current={reading ? undefined : 'page'} className={NAV_LINK}>
                  {company}
                </Link>
                <Link to={`/companies/${company}/research`} aria-current={reading ? 'page' : undefined} className={NAV_LINK}>
                  <TabIcon path="M12 6Q6 3 2 5v15q5-2 10 1 5-3 10-1V5q-5-2-10 1v15" />
                  Research
                </Link>
              </>
            )}
            <RunsLink className={NAV_LINK} />
          </nav>
        </div>
      </header>
      <main
        id="main"
        ref={main}
        tabIndex={-1}
        className="mx-auto max-w-content px-12 pb-64 tablet:px-20 desktop:px-32"
      >
        <Outlet />
      </main>
    </>
  )
}
