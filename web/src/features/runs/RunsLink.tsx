import { NavLink } from 'react-router'

import { useActiveRuns } from '../../api/runs.ts'

/** "Runs" in the navigation, marked with a dot on every page while any run waits or works. */
export function RunsLink({ className }: { className: string }) {
  const active = useActiveRuns().data?.length ?? 0

  return (
    <NavLink
      to="/runs"
      // One string: a browser puts a space before the comma of text built from two elements.
      aria-label={active > 0 ? `Runs, ${active} waiting or working` : undefined}
      className={className}
    >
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
        <path d="M2 12h5l4-9 4 18 3-9h4" />
      </svg>
      Runs
      {active > 0 && (
        <span aria-hidden="true" className="size-dot flex-none rounded-full bg-fine" />
      )}
    </NavLink>
  )
}
